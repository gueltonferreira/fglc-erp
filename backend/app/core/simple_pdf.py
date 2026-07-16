"""Gerador PDF minimalista sem dependências externas (texto Helvetica)."""

from __future__ import annotations


def build_text_pdf(title: str, lines: list[str]) -> bytes:
    """Constrói um PDF A4 simples com título e linhas de texto."""
    safe_title = _pdf_escape(title)
    content_lines = [f'BT /F1 16 Tf 50 780 Td ({safe_title}) Tj ET']
    y = 750
    for line in lines:
        if y < 50:
            break
        content_lines.append(f'BT /F1 11 Tf 50 {y} Td ({_pdf_escape(line)}) Tj ET')
        y -= 18
    stream = '\n'.join(content_lines).encode('latin-1', errors='replace')

    objects: list[bytes] = []
    objects.append(b'1 0 obj<< /Type /Catalog /Pages 2 0 R >>endobj\n')
    objects.append(b'2 0 obj<< /Type /Pages /Kids [3 0 R] /Count 1 >>endobj\n')
    objects.append(
        b'3 0 obj<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] '
        b'/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>endobj\n'
    )
    objects.append(
        f'4 0 obj<< /Length {len(stream)} >>stream\n'.encode('ascii')
        + stream
        + b'\nendstream\nendobj\n'
    )
    objects.append(b'5 0 obj<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>endobj\n')

    out = bytearray(b'%PDF-1.4\n')
    offsets = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)

    xref_pos = len(out)
    out.extend(f'xref\n0 {len(offsets)}\n'.encode('ascii'))
    out.extend(b'0000000000 65535 f \n')
    for offset in offsets[1:]:
        out.extend(f'{offset:010d} 00000 n \n'.encode('ascii'))
    out.extend(
        f'trailer<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n'.encode(
            'ascii'
        )
    )
    return bytes(out)


def _pdf_escape(value: str) -> str:
    return (
        value.replace('\\', '\\\\')
        .replace('(', '\\(')
        .replace(')', '\\)')
        .replace('\r', ' ')
        .replace('\n', ' ')
    )
