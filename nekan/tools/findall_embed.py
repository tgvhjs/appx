#!/usr/bin/env python3
"""FindAll 원본을 네칸 스크립트에 넣거나(embed) 표시줄로 되돌린다(revert).
사용: ff_embed.py embed <nekan.ps1> <findall.txt>
      ff_embed.py revert <nekan.ps1>
네칸 파일 안의 '# <<NKFindAllSource>>' 한 줄을 here-string 블록으로 바꾼다.
줄 맨 앞이 '@ 또는 ~ 인 줄은 앞에 ~ 를 하나 붙여 감싼다(읽을 때 하나 뗀다)."""
import sys, io

MARK = '# <<NKFindAllSource>>'
HEAD = "# FindAll 원본 (줄 맨 앞의 ~ 하나는 포장 표시라서 읽을 때 뗍니다. 이 사이를 고치지 마세요)"
OPEN = "$script:NKFindAllSource = @'"

def read(p):
    b = open(p, 'rb').read()
    bom = b.startswith(b'\xef\xbb\xbf')
    if bom: b = b[3:]
    t = b.decode('utf-8')
    crlf = '\r\n' in t
    return t.replace('\r\n', '\n'), bom, crlf

def write(p, t, bom, crlf):
    if crlf: t = t.replace('\n', '\r\n')
    b = t.encode('utf-8')
    if bom: b = b'\xef\xbb\xbf' + b
    open(p, 'wb').write(b)

def encode(src):
    out = []
    for line in src.split('\n'):
        if line.startswith("'@") or line.startswith('~'):
            line = '~' + line
        out.append(line)
    if out and out[-1] == '':
        out.pop()
    return out

def decode(lines):
    return [l[1:] if l.startswith('~') else l for l in lines]

def revert_text(t):
    lines = t.split('\n')
    try:
        s = lines.index(OPEN)
    except ValueError:
        return t
    if s > 0 and lines[s-1] == HEAD:
        s -= 1
    e = lines.index("'@", s)
    return '\n'.join(lines[:s] + [MARK] + lines[e+1:])

def main():
    cmd, nk = sys.argv[1], sys.argv[2]
    t, bom, crlf = read(nk)
    t = revert_text(t)
    if cmd == 'embed':
        src, _, _ = read(sys.argv[3])
        body = encode(src)
        assert decode(body) == src.rstrip('\n').split('\n') or decode(body) == src.split('\n')[:-1], 'roundtrip'
        if t.count(MARK) != 1:
            sys.exit('marker count != 1')
        block = '\n'.join([HEAD, OPEN] + body + ["'@"])
        t = t.replace(MARK, block)
    write(nk, t, bom, crlf)

if __name__ == '__main__':
    main()
