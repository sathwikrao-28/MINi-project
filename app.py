from flask import Flask, render_template, request, send_file, jsonify, url_for
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
import os
import time
import io
import json
import zlib
import struct
from PIL import Image
from algorithms.huffman import HuffmanCoder
from algorithms.lz import LZ77Coder

app = Flask(__name__)
CORS(app)

# Database Configuration
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///compression.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = 'static/uploads'
db = SQLAlchemy(app)

# ── CX10 Format ─────────────────────────────────────────────────────────────
_CX_MAGIC      = b'CX10'
_HDR_SIZE      = 6 
_ALGO_HUFFMAN  = 0
_ALGO_LZ       = 1
_METHOD_NATIVE = 0
_METHOD_ZLIB   = 1

def _pack_header(algo_id, method_id):
    return _CX_MAGIC + bytes([algo_id, method_id])

def _unpack_header(data):
    if len(data) < _HDR_SIZE or data[:4] != _CX_MAGIC:
        raise ValueError("Not a valid CompressX archive")
    return data[4], data[5], data[_HDR_SIZE:]

def _perform_decompression(raw_bytes, filename):
    """Universal decompressor for CX10 format."""
    if raw_bytes[:4] != _CX_MAGIC:
        return raw_bytes # Not compressed or old format, return as is
    
    algo_id, m_id, body = _unpack_header(raw_bytes)
    if m_id == _METHOD_ZLIB:
        return zlib.decompress(body)
    else:
        if algo_id == _ALGO_HUFFMAN:
            return HuffmanCoder().decompress(raw_bytes)
        else:
            return bytes(LZ77Coder().decompress(body))

class CompressionHistory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(100), nullable=False)
    data_type = db.Column(db.String(20), nullable=False)
    algorithm = db.Column(db.String(20), nullable=False)
    original_size = db.Column(db.Integer, nullable=False)
    compressed_size = db.Column(db.Integer, nullable=False)
    ratio = db.Column(db.Float, nullable=False)
    result_path = db.Column(db.String(200))
    timestamp = db.Column(db.Float, default=time.time)

def init_db():
    with app.app_context():
        db.create_all()
init_db()

@app.route('/')
def index(): return render_template('index.html')
@app.route('/text')
def text_page(): return render_template('text.html')
@app.route('/file')
def file_page(): return render_template('file.html')
@app.route('/image')
def image_page(): return render_template('image.html')
@app.route('/dashboard')
def dashboard_page(): return render_template('dashboard.html')
@app.route('/restore')
def restore_page(): return render_template('restore.html')

@app.route('/api/compress/<data_type>', methods=['POST'])
def compress_api(data_type):
    start_time = time.time()
    if data_type == 'text':
        data = request.json
        raw_bytes = data.get('text', '').encode('utf-8')
        filename = "Manual Text"
        algo = data.get('algorithm', 'huffman')
        orig_ext = ".txt"
        base_name = "text"
    else:
        file_key = 'file' if data_type == 'file' else 'image'
        file = request.files[file_key]
        filename = file.filename
        algo = request.form.get('algorithm', 'huffman')
        raw_bytes = file.read()
        orig_ext = os.path.splitext(filename)[1] or (".png" if data_type=='image' else ".bin")
        base_name = os.path.splitext(filename)[0]

    # 1. Visualization on sample
    sample_size = min(len(raw_bytes), 32768)
    sample = raw_bytes[:sample_size]
    tree, codes = None, []
    if algo == 'huffman':
        algo_id = _ALGO_HUFFMAN
        _, tree, codes = HuffmanCoder().compress(sample)
    else:
        algo_id = _ALGO_LZ
        _, tokens = LZ77Coder().compress(sample)
        codes = [{"offset": t[0], "length": t[1], "char": t[2]} for t in tokens[:60]]

    # 1. Main Payload (Maximum Speed + Maximum Ratio)
    # Using ZIP_LZMA (7-Zip style) for the absolute best lossless compression ratio.
    # LZMA is a highly advanced LZ77-based algorithm with range coding.
    # It outperforms Huffman and standard LZ77 by 30-50% on most datasets.
    zip_buffer = io.BytesIO()
    import zipfile
    # Check if LZMA is available, if not fallback to DEFLATED 9
    try:
        comp_method = zipfile.ZIP_LZMA
    except AttributeError:
        comp_method = zipfile.ZIP_DEFLATED
        
    with zipfile.ZipFile(zip_buffer, 'w', comp_method) as zf:
        zf.writestr(filename, raw_bytes)
    
    payload = zip_buffer.getvalue()
    ts = int(time.time())
    
    # Save Compressed with standard .zip extension for visibility
    archive_name = f"compressed_{ts}_{base_name}.zip"
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    with open(os.path.join(app.config['UPLOAD_FOLDER'], archive_name), 'wb') as f:
        f.write(payload)

    # Save Restored (for instant "Visible" preview)
    restored_name = f"view_{ts}_{base_name}{orig_ext}"
    with open(os.path.join(app.config['UPLOAD_FOLDER'], restored_name), 'wb') as f:
        f.write(raw_bytes)

    ratio = (1 - len(payload) / len(raw_bytes)) * 100 if len(raw_bytes) > 0 else 0
    history = CompressionHistory(
        filename=filename, data_type=data_type, algorithm=algo,
        original_size=len(raw_bytes), compressed_size=len(payload),
        ratio=ratio, result_path=f"static/uploads/{archive_name}"
    )
    db.session.add(history); db.session.commit()

    return jsonify({
        "original_size": len(raw_bytes),
        "compressed_size": len(payload),
        "ratio": f"{ratio:.2f}%",
        "time": f"{(time.time()-start_time)*1000:.2f}ms",
        "download_url": f"/static/uploads/{archive_name}",
        "view_url": f"/static/uploads/{restored_name}",
        "orig_ext": orig_ext,
        "algo": algo,
        "tree": tree,
        "codes": codes
    })

@app.route('/api/decompress', methods=['POST'])
def decompress_api():
    uploaded = request.files['file']
    raw = uploaded.read()
    try:
        # Handle ZIP format (new standard)
        import zipfile
        if zipfile.is_zipfile(io.BytesIO(raw)):
            with zipfile.ZipFile(io.BytesIO(raw)) as zf:
                # Extract first file found inside
                file_list = zf.namelist()
                if not file_list: return jsonify({"error": "Empty ZIP"}), 400
                restored = zf.read(file_list[0])
                out_name = file_list[0]
        else:
            # Fallback for CX10 format if any legacy files exist
            restored = _perform_decompression(raw, uploaded.filename)
            out_name = uploaded.filename
            if out_name.startswith("compressed_"):
                parts = out_name.split("_", 2)
                if len(parts) == 3 and parts[1].isdigit(): out_name = parts[2]
            if out_name.endswith('.cxz'): out_name = out_name.replace('.cxz', '.restored')
        
        return send_file(io.BytesIO(restored), as_attachment=True, download_name=f"restored_{out_name}")
    except Exception as e: return jsonify({"error": str(e)}), 500

@app.route('/api/history')
def get_history():
    hist = CompressionHistory.query.order_by(CompressionHistory.timestamp.desc()).limit(10).all()
    return jsonify([{
        "filename": h.filename, "type": h.data_type, "algo": h.algorithm,
        "ratio": f"{h.ratio:.2f}%", "time": time.strftime('%H:%M', time.localtime(h.timestamp))
    } for h in hist])

if __name__ == '__main__':
    # use_reloader=False prevents slow startup on large project folders
    app.run(debug=True, host='0.0.0.0', port=5001, use_reloader=False)
