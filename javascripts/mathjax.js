// MathJax configuration for quantum notation
window.MathJax = {
  tex: {
    inlineMath: [["\\(", "\\)"]],
    displayMath: [["\\[", "\\]"]],
    processEscapes: true,
    processEnvironments: true,
    macros: {
      // Quantum state notation
      'ket': ['\\left|#1\\right\\rangle', 1],
      'bra': ['\\left\\langle#1\\right|', 1],
      'braket': ['\\left\\langle#1\\middle|#2\\right\\rangle', 2],
      'ketbra': ['\\left|#1\\right\\rangle\\left\\langle#2\\right|', 2],
      
      // Quantum gates
      'X': '\\sigma_x',
      'Y': '\\sigma_y', 
      'Z': '\\sigma_z',
      'H': '\\text{H}',
      'CNOT': '\\text{CNOT}',
      'CZ': '\\text{CZ}',
      
      // Bell states
      'phiplus': '\\frac{1}{\\sqrt{2}}(\\ket{00} + \\ket{11})',
      'phiminus': '\\frac{1}{\\sqrt{2}}(\\ket{00} - \\ket{11})',
      'psiplus': '\\frac{1}{\\sqrt{2}}(\\ket{01} + \\ket{10})',
      'psiminus': '\\frac{1}{\\sqrt{2}}(\\ket{01} - \\ket{10})',
      
      // Common quantum operations
      'tr': '\\text{tr}',
      'prob': '\\text{Pr}',
      'fidelity': 'F',
      
      // Network notation
      'network': '\\mathcal{N}',
      'channel': '\\mathcal{C}',
      'protocol': '\\mathcal{P}'
    }
  },
  options: {
    ignoreHtmlClass: "tex2jax_ignore",
    processHtmlClass: "tex2jax_process"
  }
};
