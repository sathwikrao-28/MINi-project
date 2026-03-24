window.drawVisualization = (data, algo, containerId) => {
    const canvas = document.getElementById(containerId);
    if (!canvas) return;
    canvas.innerHTML = ''; // Clear previous

    if (algo === 'huffman' && data.tree) {
        drawHuffmanTree(data.tree, containerId);
        const desc = document.getElementById(containerId.replace('canvas', 'viz-desc'));
        if (desc) desc.textContent = 'Huffman Tree: Bit-path representation of character frequencies.';
    } else if (algo === 'lz') {
        renderLZDictionary(data.codes, containerId);
        const desc = document.getElementById(containerId.replace('canvas', 'viz-desc'));
        if (desc) desc.textContent = 'LZ77 Tokens: (Offset, Length, Next Char) showing sliding window dictionary usage.';
    } else if (algo === 'pillow') {
        canvas.innerHTML = `
            <div class="empty-state">
                <p>Pillow uses lossy DCT quantization for image optimization.</p>
                <small>No discrete tree/dictionary to display for this perceptual model.</small>
            </div>
        `;
    }
};

function drawHuffmanTree(treeData, containerId) {
    const container = document.getElementById(containerId);
    const width = Math.max(container.offsetWidth, 800);
    const height = 500;

    const svg = d3.select("#" + containerId)
        .append("svg")
        .attr("width", "100%")
        .attr("height", height)
        .attr("viewBox", `0 0 ${width} ${height}`)
        .append("g")
        .attr("transform", "translate(0, 40)");

    const treeLayout = d3.tree().size([width, height - 120]);

    // Huffman tree uses 'left' and 'right' instead of 'children'
    const root = d3.hierarchy(treeData, d => {
        const children = [];
        if (d.left) children.push(d.left);
        if (d.right) children.push(d.right);
        return children.length > 0 ? children : null;
    });
    treeLayout(root);

    svg.selectAll(".link")
        .data(root.links())
        .enter().append("path")
        .attr("class", "link")
        .style("stroke", "rgba(255,255,255,0.1)")
        .style("fill", "none")
        .style("stroke-width", "2px")
        .attr("d", d3.linkVertical()
            .x(d => d.x)
            .y(d => d.y));

    const node = svg.selectAll(".node")
        .data(root.descendants())
        .enter().append("g")
        .attr("class", "node")
        .attr("transform", d => `translate(${d.x},${d.y})`);

    node.append("circle")
        .attr("r", 6)
        .style("fill", d => (d.data.char !== null && d.data.char !== undefined) ? "var(--secondary)" : "var(--primary)")
        .style("stroke", "white")
        .style("stroke-width", "1px");

    node.append("text")
        .attr("dy", ".35em")
        .attr("y", d => d.children ? -20 : 20)
        .style("text-anchor", "middle")
        .style("fill", "white")
        .style("font-size", "10px")
        .text(d => {
            if (d.data.char !== null && d.data.char !== undefined) {
                const c = d.data.char;
                return c === " " ? "[space]" : (c.length === 1 ? c : `Byte:${c}`);
            }
            return d.data.freq;
        });
}

function renderLZDictionary(tokens_str, containerId) {
    const container = document.getElementById(containerId);

    // tokens_str might be a string representation of a list of tuples from Python
    // e.g. "[(0, 0, 72), (0, 0, 101), ...]"
    // We'll try to parse it or just show it cleanly

    let tokens = [];
    try {
        // Simple regex to extract numbers from "[(0, 0, 72), ...]"
        const matches = tokens_str.match(/\(\d+, \d+, \d+\)/g);
        if (matches) {
            tokens = matches.slice(0, 15).map(m => {
                const parts = m.replace(/[()]/g, '').split(', ');
                return { offset: parts[0], length: parts[1], char: parts[2] };
            });
        }
    } catch (e) {
        console.error("Failed to parse LZ tokens", e);
    }

    if (tokens.length === 0) {
        container.innerHTML = `<div class="code-block">${tokens_str}</div>`;
        return;
    }

    let html = `
        <div class="lz-visualization">
            <table>
                <thead>
                    <tr>
                        <th>Step</th>
                        <th>Offset</th>
                        <th>Length</th>
                        <th>Next Char / Literal</th>
                    </tr>
                </thead>
                <tbody>
    `;

    tokens.forEach((t, i) => {
        const isLiteral = t.offset == 0 && t.length == 0;
        const charDisplay = String.fromCharCode(t.char);
        const safeChar = t.char > 32 && t.char < 127 ? charDisplay : `[${t.char}]`;

        html += `
            <tr>
                <td>${i + 1}</td>
                <td>${t.offset}</td>
                <td>${t.length}</td>
                <td style="color:${isLiteral ? '#ec4899' : '#10b981'}">
                    ${isLiteral ? `Literal: ${safeChar}` : `Match + ${safeChar}`}
                </td>
            </tr>
        `;
    });

    html += `
                </tbody>
            </table>
            <p style="font-size: 0.8rem; color: var(--text-dim); margin-top: 1rem;">
                Showing first 15 dictionary steps...
            </p>
        </div>
    `;

    container.innerHTML = html;
}
