#!/usr/bin/env python3
# 생성된 help 폴더를 NeKan 스크립트의 '# <<NKHelpFiles>>' 자리에 here-string 사전으로 넣는다.
# 사용: embed.py <help폴더> <스크립트(LF, BOM 가능)>
import os, sys
help_dir, script = sys.argv[1], sys.argv[2]
order = ['index.html'] + sorted(f for f in os.listdir(help_dir) if f[0].isdigit()) + ['style.css']
assert sorted(order) == sorted(os.listdir(help_dir)), os.listdir(help_dir)
parts = ['# 자세한 도움말 원본 (도움말을 열 때 %LOCALAPPDATA%\\NeKan\\help 에 풀어 놓는다)',
         '$script:NKHelpFiles = [ordered]@{']
for name in order:
    text = open(os.path.join(help_dir, name), encoding='utf-8').read().replace('\r\n', '\n').rstrip('\n')
    for line in text.split('\n'):
        assert not line.startswith("'@"), (name, line)
    parts.append(f"    '{name}' = @'\n{text}\n'@")
parts.append('}')
block = '\n'.join(parts)
raw = open(script, 'rb').read()
bom = raw.startswith(b'\xef\xbb\xbf')
src = raw[3:].decode('utf-8') if bom else raw.decode('utf-8')
marker = '# <<NKHelpFiles>>'
assert src.count(marker) == 1, src.count(marker)
src = src.replace(marker, block)
open(script, 'wb').write((b'\xef\xbb\xbf' if bom else b'') + src.encode('utf-8'))
print('embedded', len(order), 'files,', len(block.encode('utf-8')), 'bytes')
