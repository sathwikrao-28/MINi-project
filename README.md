# CompressX | Universal Data Compression Platform

A premium, web-based tool for lossless data compression using Huffman Coding and LZ77 algorithms.

## Features
- **Unified Platform**: Supports text, image, and general file data.
- **Advanced Algorithms**: Choose between Huffman (frequency-based) and LZ77 (sequence-based) compression.
- **Real-time Analytics**: View compression ratio, size savings, and processing speed instantly.
- **Batch Processing**: Upload and compress multiple files simultaneously.
- **Modern UI**: Stunning dark-mode interface with glassmorphism and smooth animations.

## Architecture
- **Huffman Coding**: Implements a binary heap tree for frequency-based encoding.
- **LZ77**: Uses a sliding window (4KB dictionary) to identify and replace repetitive bit sequences.
- **Pure JavaScript**: No external dependencies or backend required; all processing happens in the browser.

## How to Run
1. Open `index.html` in any modern web browser.
2. Drag and drop files or click to browse.
3. Select your preferred algorithm.
4. Click **Compress Files**.
5. Download your compressed `.cx` files from the history list.

## Development
- Frontend: HTML5, Vanilla CSS3 (Custom Design System)
- Logic: ES6+ JavaScript
- Fonts: Google Fonts (Outfit & Inter)
