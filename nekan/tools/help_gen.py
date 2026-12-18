#!/usr/bin/env python3
# 네칸 자세한 도움말 생성기. 출력: argv[1]/help 폴더 (스크립트에 내장할 원본)
import os, sys

OUT = sys.argv[1]
HELP = os.path.join(OUT, 'help')
os.makedirs(HELP, exist_ok=True)
VERSION = '2.9.5'

CSS = r"""
:root { --navy:#1f3a5f; --accent:#2f6fb2; --light:#eef3f9; --line:#d5dde8; --warn:#fff4e0; --ok:#e9f6ec; }
* { box-sizing: border-box; }
body { margin:0; font-family:'맑은 고딕','Malgun Gothic',sans-serif; font-size:15px; line-height:1.7; color:#1d2733; background:#f6f8fb; }
header.top { background:var(--navy); color:#fff; padding:14px 28px; display:flex; align-items:center; gap:18px; flex-wrap:wrap; }
header.top a.brand { color:#fff; font-weight:bold; font-size:18px; text-decoration:none; }
header.top span.ver { opacity:.75; font-size:13px; }
header.top nav { margin-left:auto; font-size:14px; }
header.top nav a { color:#dbe7f5; margin-left:14px; text-decoration:none; }
header.top nav a:hover { color:#fff; text-decoration:underline; }
.wrap { display:flex; max-width:1180px; margin:0 auto; }
aside.toc { width:240px; flex:none; padding:22px 12px 22px 22px; font-size:14px; position:sticky; top:0; align-self:flex-start; }
aside.toc ol { margin:0; padding-left:22px; }
aside.toc li { margin:3px 0; }
aside.toc a { color:var(--navy); text-decoration:none; }
aside.toc a:hover { text-decoration:underline; }
aside.toc li.on > a { font-weight:bold; color:var(--accent); }
main { flex:1; min-width:0; background:#fff; margin:18px 22px 30px 0; padding:26px 36px 36px; border:1px solid var(--line); border-radius:8px; }
h1 { color:var(--navy); font-size:26px; margin:0 0 6px; }
p.lead { color:#4a5a6e; margin-top:0; font-size:16px; }
h2 { color:var(--navy); font-size:19px; margin:30px 0 8px; padding-bottom:4px; border-bottom:2px solid var(--light); }
h3 { font-size:16px; margin:20px 0 6px; }
table { border-collapse:collapse; width:100%; margin:10px 0 16px; font-size:14px; }
th, td { border:1px solid var(--line); padding:7px 10px; text-align:left; vertical-align:top; }
th { background:var(--light); color:var(--navy); white-space:nowrap; }
td.k, kbd { white-space:nowrap; }
kbd { display:inline-block; font-family:Consolas,'맑은 고딕',monospace; font-size:13px; background:#f3f5f8; border:1px solid #c5cedb; border-bottom-width:2px; border-radius:4px; padding:0 6px; margin:0 1px; line-height:1.6; }
code { font-family:Consolas,monospace; background:#f3f5f8; padding:1px 5px; border-radius:3px; font-size:13.5px; }
pre { background:#f3f5f8; border:1px solid var(--line); padding:10px 14px; border-radius:6px; overflow-x:auto; font-size:13.5px; line-height:1.5; }
.box { border-left:4px solid var(--accent); background:var(--light); padding:10px 14px; margin:14px 0; border-radius:0 6px 6px 0; }
.box.warn { border-color:#e0a030; background:var(--warn); }
.box.ok { border-color:#3c9a55; background:var(--ok); }
.box p { margin:4px 0; }
ol.steps > li { margin:6px 0; }
.cards { display:grid; grid-template-columns:repeat(auto-fill,minmax(250px,1fr)); gap:12px; margin:14px 0; }
.card { display:block; border:1px solid var(--line); border-radius:8px; padding:12px 14px; text-decoration:none; color:inherit; background:#fff; }
.card:hover { border-color:var(--accent); box-shadow:0 2px 6px rgba(31,58,95,.12); }
.card b { color:var(--navy); display:block; margin-bottom:2px; }
.card span { font-size:13.5px; color:#4a5a6e; }
footer.pager { display:flex; justify-content:space-between; margin-top:34px; padding-top:14px; border-top:1px solid var(--line); font-size:14px; }
footer.pager a { color:var(--accent); text-decoration:none; }
/* 화면 구성 그림 */
.mock { border:2px solid var(--navy); border-radius:6px; overflow:hidden; font-size:12.5px; margin:14px 0 6px; user-select:none; }
.mock .bar1 { background:var(--navy); color:#fff; padding:6px 8px; display:flex; gap:6px; align-items:center; flex-wrap:wrap; }
.mock .bar2 { background:var(--light); padding:5px 8px; display:flex; gap:4px; flex-wrap:wrap; border-bottom:1px solid var(--line); }
.mock .chip { border:1px solid rgba(255,255,255,.5); border-radius:3px; padding:0 6px; }
.mock .bar2 .chip { border-color:#b9c6d6; background:#fff; }
.mock .q { flex:1; min-width:120px; background:#fff; color:#888; border-radius:3px; padding:0 6px; }
.mock .body { display:flex; min-height:230px; background:#dfe6ef; }
.mock .tree { width:140px; background:#fff; border-right:4px solid #dfe6ef; padding:4px 6px; line-height:1.55; }
.mock .panes { flex:1; display:grid; grid-template-columns:1fr 1fr; grid-template-rows:1fr 1fr; gap:4px; padding:0; }
.mock .pane { background:#fff; border:3px solid #dfe6ef; display:flex; flex-direction:column; }
.mock .pane.on { border-color:var(--accent); }
.mock .ph { display:flex; align-items:center; gap:4px; background:#f3f5f8; padding:2px 4px; }
.mock .num { background:#dfe6ef; color:var(--navy); padding:0 6px; font-weight:bold; }
.mock .pane.on .num { background:var(--accent); color:#fff; }
.mock .tab { border:1px solid #c5cedb; border-bottom:none; background:#fff; padding:0 6px; }
.mock .pb { display:flex; gap:3px; padding:2px 4px; align-items:center; }
.mock .addr { flex:1; border:1px solid #c5cedb; padding:0 4px; color:#555; }
.mock .lst { flex:1; padding:2px 6px; color:#555; line-height:1.5; }
.mock .lst .hd { color:var(--navy); font-weight:bold; border-bottom:1px solid var(--line); }
.mock .st { background:#f3f5f8; padding:0 6px; color:#666; font-size:11.5px; }
.mock .notice { background:var(--navy); color:#fff; padding:3px 8px; }
.mock .n { display:inline-block; min-width:18px; height:18px; line-height:18px; border-radius:9px; background:#e0503a; color:#fff; text-align:center; font-size:11px; font-weight:bold; margin-right:2px; }
@media (max-width:820px) { aside.toc { display:none; } main { margin:12px; padding:20px; } }
@media print { header.top, aside.toc, footer.pager { display:none; } main { border:none; margin:0; } }
"""

PAGES = []  # (file, title, summary, body)

def page(file, title, summary, body):
    PAGES.append((file, title, summary, body))

def k(*keys):
    return ' + '.join('<kbd>%s</kbd>' % x for x in keys)

# ---------------------------------------------------------------- 01
page('01-start.html', '설치와 실행', '받은 파일 하나로 실행하고 바탕 화면 아이콘을 만드는 방법', f"""
<p class="lead">설치 과정은 없습니다. 받은 파일 하나의 확장자를 바꾸고 <b>PowerShell에서 실행</b>을 누르면 됩니다. 이 설명서도 그 파일 안에 들어 있습니다.</p>

<h2>준비물</h2>
<ul>
<li>Windows 10 또는 Windows 11 (Windows에 기본으로 들어 있는 Windows PowerShell 5.1로 실행됩니다)</li>
<li>따로 설치할 프로그램은 없습니다. 관리자 권한도 필요 없습니다.</li>
<li>드라이브 전체를 찾는 <b>FindAll</b>(파일 이름 색인 검색 프로그램)도 이 파일 하나에 들어 있습니다. 따로 받을 것이 없습니다. → <a href="08-search.html">검색과 FindAll</a></li>
</ul>

<h2>처음 실행하기</h2>
<ol class="steps">
<li>받은 파일(예: <code>NeKan-v{VERSION}.txt</code>)을 계속 둘 폴더로 옮깁니다. (예: <code>문서\\NeKan</code>) 다운로드 폴더에 두었다가 정리하면서 지우는 일이 없도록 하기 위해서입니다.</li>
<li>파일 이름 끝의 <b>.txt</b>를 <b>.ps1</b>로 바꿉니다. 바꿀지 묻는 창이 뜨면 <b>예</b>를 누릅니다.
    <br>확장자가 안 보이면 탐색기 위쪽 <b>보기 → 표시 → 파일 확장명</b>을 켭니다. (Windows 10은 <b>보기</b> 탭의 <b>파일 확장명</b> 체크)</li>
<li>파일을 오른쪽 클릭 → <b>속성</b> → 아래쪽에 <b>차단 해제</b> 칸이 있으면 체크하고 <b>확인</b>을 누릅니다. (인터넷이나 메신저로 받은 파일에 Windows가 붙이는 표시를 지웁니다. 칸이 없으면 건너뜁니다.)</li>
<li>파일을 오른쪽 클릭 → <b>PowerShell에서 실행</b>을 누릅니다. Windows 11에서는 <b>더 많은 옵션 표시</b> 안에 있습니다.</li>
<li>네칸 창과 함께 <b>빠른 도움말</b> 창이 뜹니다. 한 번 읽고 닫으면 다음부터는 뜨지 않습니다. 필요할 때는 <kbd>F1</kbd>이나 위쪽 <b>도움말</b> 버튼을 누르세요.</li>
</ol>

<div class="box ok">
<p><b>바탕 화면 아이콘 만들기 (한 번만)</b></p>
<p>빠른 도움말 창 아래쪽 <b>바탕 화면 바로 가기</b> 버튼을 누르면 바탕 화면에 <b>네칸 NeKan</b> 아이콘이 생깁니다. 다음부터는 이 아이콘을 두 번 클릭해 실행하면 됩니다. 파일을 다른 폴더로 옮기면 아이콘이 옛 위치를 가리키므로, 옮긴 뒤 한 번 더 만들어 주세요.</p>
</div>

<div class="box warn">
<p><b>'PowerShell에서 실행'을 눌렀더니 메모장이 열리거나 메뉴가 안 보이면</b></p>
<p>확장자가 아직 .txt인 경우입니다. 2번을 다시 확인해 주세요. 그래도 없으면 <a href="11-trouble.html">문제 해결</a>의 '명령으로 실행하기'를 따라 하세요.</p>
</div>

<h2>작업 표시줄에 고정하기</h2>
<ol class="steps">
<li>네칸을 실행한 상태에서 작업 표시줄의 네칸 아이콘을 오른쪽 클릭합니다.</li>
<li><b>작업 표시줄에 고정</b>을 누릅니다. 다음부터는 이 아이콘으로 바로 실행됩니다.</li>
</ol>
<p>네칸은 PowerShell 아이콘이 아니라 자기 아이콘으로 작업 표시줄에 따로 묶여 표시됩니다.</p>

<h2>새 버전으로 바꾸기</h2>
<ol class="steps">
<li>네칸을 닫습니다.</li>
<li>새로 받은 파일을 위와 같은 방법으로 .ps1로 바꿔 같은 폴더에 둡니다. 옛 파일은 지워도 됩니다.</li>
<li>새 파일로 실행한 뒤 <b>바탕 화면 바로 가기</b>를 한 번 더 만들고, 작업 표시줄에 고정했다면 다시 고정합니다.</li>
</ol>
<p>설정과 즐겨찾기는 파일과 따로 저장되므로 새 버전에서도 그대로 이어집니다. (<a href="10-settings.html">설정 저장과 초기화</a> 참고)</p>

<h2>지우기</h2>
<p>파일과 바탕 화면 아이콘을 지우면 됩니다. 설정까지 지우려면 <a href="10-settings.html">설정 저장 위치</a>의 NeKan 폴더도 지우세요.</p>
<p>네칸은 한 번에 하나만 실행됩니다. 이미 실행 중이면 '네칸이 이미 실행 중입니다' 안내가 뜹니다.</p>
""")

# ---------------------------------------------------------------- 02
page('02-screen.html', '화면 구성', '창의 각 부분이 하는 일', f"""
<p class="lead">네칸 창은 위에서부터 <b>위쪽 줄 · 도구 줄 · 폴더 트리와 칸들 · 알림 줄</b>로 되어 있습니다.</p>

<div class="mock" aria-label="네칸 화면 구성 그림">
 <div class="bar1"><b>네칸 NeKan</b> <span class="n">1</span>
  <span class="chip">1</span><span class="chip">2</span><span class="chip">3</span><span class="chip">4</span><span class="chip">▾</span> <span class="n">2</span>
  <span class="q">검색어 입력</span> <span class="n">3</span>
  <span class="chip">하위 검색</span><span class="chip">색인</span><span class="chip">FindAll 창</span><span class="chip">윈도우 검색</span></div>
 <div class="bar2"><span class="n">4</span><span class="chip">복사</span><span class="chip">잘라내기</span><span class="chip">붙여넣기</span><span class="chip">삭제</span><span class="chip">이름 변경</span><span class="chip">새 폴더</span><span class="chip">…</span><span class="chip">즐겨찾기</span><span class="chip">보기</span><span class="chip">폴더 트리</span><span class="chip">도움말</span></div>
 <div class="body">
  <div class="tree"><span class="n">5</span><b>폴더 트리</b><br>▸ 바탕 화면<br>▸ 문서<br>▾ 즐겨찾기<br>▸ Windows 바로 가기<br>▸ 로컬 디스크 (C:)</div>
  <div class="panes">
   <div class="pane on"><div class="ph"><span class="num">1</span><span class="tab">업무</span><span class="tab">사진</span> <span class="n">6</span> <span style="margin-left:auto">+ ×</span></div>
     <div class="pb">← → ↑ <span class="addr">C:\\업무</span> <span class="n">7</span> ↻ <span class="chip" style="border:1px solid #c5cedb">필터</span> <span class="n">8</span></div>
     <div class="lst"><div class="hd">이름 · 형식 · 크기 · 수정 날짜 <span class="n">9</span></div>보고서.xlsx<br>회의록.docx</div>
     <div class="st">2개 항목 <span class="n">10</span></div></div>
   <div class="pane"><div class="ph"><span class="num">2</span><span class="tab">다운로드</span></div><div class="lst">…</div></div>
   <div class="pane"><div class="ph"><span class="num">3</span><span class="tab">문서</span></div><div class="lst">…</div></div>
   <div class="pane"><div class="ph"><span class="num">4</span><span class="tab">D:\\</span></div><div class="lst">…</div></div>
  </div>
 </div>
 <div class="notice">알림 줄 : 방금 한 일의 결과나 오류가 여기에 짧게 나옵니다. <span class="n">11</span></div>
</div>
<p style="font-size:13px;color:#666">그림은 이해를 돕기 위한 단순화한 모습입니다. 실제 버튼 위치와 모양은 조금 다를 수 있습니다.</p>

<table>
<tr><th>번호</th><th>부분</th><th>하는 일</th></tr>
<tr><td>1</td><td>제목</td><td>프로그램 이름입니다.</td></tr>
<tr><td>2</td><td>칸 수 버튼</td><td>1~4 버튼으로 칸 수를 바꿉니다. ▾ 버튼이나 숫자 버튼 오른쪽 클릭으로 다른 배치를 고릅니다. → <a href="03-layout.html">칸과 배치</a></td></tr>
<tr><td>3</td><td>검색칸과 검색 버튼</td><td>찾을 말을 넣고 네 가지 방법 중 하나로 찾습니다. → <a href="08-search.html">검색과 FindAll</a></td></tr>
<tr><td>4</td><td>도구 줄</td><td>선택한 칸에 대해 복사, 붙여넣기, 새 폴더, 즐겨찾기, 보기 설정 같은 일을 합니다.</td></tr>
<tr><td>5</td><td>폴더 트리</td><td>폴더 구조를 나무 모양으로 보여 주고, 클릭하면 선택한 칸이 그 폴더로 이동합니다. → <a href="05-tree.html">폴더 트리와 즐겨찾기</a></td></tr>
<tr><td>6</td><td>칸 머리 (번호 · 탭)</td><td>왼쪽 숫자가 칸 번호입니다. 선택한 칸은 번호와 테두리가 파란색이 됩니다. 탭을 눌러 폴더를 바꾸고 + 로 새 탭, × 로 탭을 닫습니다. → <a href="04-tabs.html">탭</a></td></tr>
<tr><td>7</td><td>주소창</td><td>지금 폴더의 전체 경로입니다. 클릭하면 경로 전체가 선택되어 바로 덮어 쓸 수 있습니다. 경로를 넣고 <kbd>Enter</kbd>를 누르면 이동합니다. ← → ↑ 는 뒤로 · 앞으로 · 상위 폴더입니다.</td></tr>
<tr><td>8</td><td>필터와 칸 버튼</td><td>↻ 는 새로 고침, 필터 칸은 목록 거르기입니다. 그 오른쪽 작은 버튼은 새 폴더 · 붙여넣기 · 이름 바꾸기 · 삭제 · 더 보기입니다.</td></tr>
<tr><td>9</td><td>목록과 열 머리글</td><td>파일과 폴더 목록입니다. 머리글을 클릭하면 정렬, 오른쪽 클릭하면 보일 열을 고릅니다. → <a href="07-list.html">목록 · 열 · 정렬</a></td></tr>
<tr><td>10</td><td>칸 상태 줄</td><td>항목 수, 불러오는 중 같은 그 칸의 상태를 보여 줍니다.</td></tr>
<tr><td>11</td><td>알림 줄</td><td>복사 완료, 오류 같은 짧은 알림이 나옵니다. 무언가 안 될 때 먼저 여기를 보세요.</td></tr>
</table>

<h2>'선택한 칸'이란</h2>
<p>도구 줄 버튼, 단축키, 폴더 트리 클릭은 모두 <b>선택한 칸</b>(번호와 테두리가 파란 칸)에 적용됩니다. 칸 안 아무 곳이나 클릭하면 그 칸이 선택됩니다. 키보드로는 <kbd>Alt</kbd> + <kbd>1</kbd>~<kbd>4</kbd>로 고르고 <kbd>F6</kbd>으로 다음 칸으로 넘어갑니다.</p>
""")

# ---------------------------------------------------------------- 03
page('03-layout.html', '칸과 배치', '칸 수와 모양을 바꾸고 칸 크기를 조절하는 방법', f"""
<p class="lead">칸은 최대 4개까지 띄울 수 있고, 같은 칸 수라도 여러 가지 모양으로 배치할 수 있습니다.</p>

<h2>칸 수 바꾸기</h2>
<ul>
<li>위쪽의 <b>1 · 2 · 3 · 4</b> 버튼을 누르면 그 칸 수로 바뀝니다.</li>
<li>각 숫자 버튼은 마지막으로 고른 배치를 기억합니다. 예를 들어 3칸을 '위 1 + 아래 2'로 골랐다면, 다음에 3을 누를 때도 그 모양으로 열립니다.</li>
</ul>

<h2>배치 모양 고르기</h2>
<p><b>▾</b> 버튼을 누르면 모든 배치가, 숫자 버튼을 <b>오른쪽 클릭</b>하면 그 칸 수의 배치만 나옵니다.</p>
<table>
<tr><th>칸 수</th><th>고를 수 있는 배치</th></tr>
<tr><td>1칸</td><td>1칸</td></tr>
<tr><td>2칸</td><td>좌우 2칸 · 위아래 2칸</td></tr>
<tr><td>3칸</td><td>왼쪽 1 + 오른쪽 2 · 왼쪽 2 + 오른쪽 1 · 위 1 + 아래 2 · 위 2 + 아래 1 · 세로 3열 · 가로 3행</td></tr>
<tr><td>4칸</td><td>2×2 격자 · 왼쪽 1 + 오른쪽 3 · 왼쪽 3 + 오른쪽 1 · 위 1 + 아래 3 · 위 3 + 아래 1 · 세로 4열 · 가로 4행</td></tr>
</table>

<h2>칸 크기 조절</h2>
<ul>
<li>칸과 칸 사이 경계선을 마우스로 끌면 크기가 바뀝니다.</li>
<li>바꾼 크기는 <b>배치마다 따로</b> 저장되어 다음 실행 때도 그대로입니다.</li>
<li>원래대로 돌리려면 ▾ 메뉴의 <b>현재 배치 칸 크기 균등하게</b>를 누릅니다.</li>
</ul>

<h2>칸을 줄여도 내용은 남습니다</h2>
<ul>
<li>4칸에서 2칸으로 줄이면 3 · 4번 칸은 화면에서만 숨겨집니다. 그 안의 탭은 지워지지 않고, 다시 4칸으로 늘리면 돌아옵니다.</li>
<li>칸 번호는 자리를 따라갑니다. 예를 들어 2×2 격자(1 2 / 3 4)에서 '위 1 + 아래 2'로 바꾸면 위는 1번, 아래는 3 · 4번 칸이 됩니다. 아래쪽 칸이 아래쪽에 그대로 남도록 한 것입니다.</li>
</ul>

<div class="box"><p><b>이럴 때 이렇게</b></p>
<p>두 폴더를 비교하며 정리할 때: 좌우 2칸 · 원본 하나와 여러 대상 폴더로 나눌 때: 왼쪽 1 + 오른쪽 3 · 긴 파일 이름을 볼 때: 위 1 + 아래 2</p></div>
""")

# ---------------------------------------------------------------- 04
page('04-tabs.html', '탭', '한 칸에서 여러 폴더를 탭으로 오가는 방법', f"""
<p class="lead">칸마다 탭을 여러 개 열 수 있습니다. 탭 하나가 폴더 하나입니다.</p>

<h2>탭 열기 · 닫기 · 옮겨 다니기</h2>
<table>
<tr><th>하고 싶은 일</th><th>마우스</th><th>키보드</th></tr>
<tr><td>새 탭 열기</td><td>탭 줄의 빈 곳 클릭, 또는 <b>+</b> 버튼</td><td>{k('Ctrl','T')}</td></tr>
<tr><td>폴더를 새 탭으로 열기</td><td>폴더를 마우스 가운데 버튼으로 클릭</td><td>{k('Ctrl','Enter')}</td></tr>
<tr><td>탭 닫기</td><td>탭을 가운데 버튼으로 클릭, 또는 <b>×</b> 버튼</td><td>{k('Ctrl','W')}</td></tr>
<tr><td>방금 닫은 탭 다시 열기</td><td></td><td>{k('Ctrl','Shift','T')} (그 칸에서 마지막으로 닫은 탭)</td></tr>
<tr><td>다음 탭 / 이전 탭</td><td>탭 클릭</td><td>{k('Ctrl','Tab')} / {k('Ctrl','Shift','Tab')}</td></tr>
</table>
<p>칸에 탭이 하나만 남으면 × 버튼은 눌리지 않습니다. 칸마다 탭이 적어도 하나는 있어야 하기 때문입니다.</p>

<h2>새 탭에 무엇을 보여 줄지 고르기</h2>
<p>탭 줄의 빈 곳이나 + 버튼을 <b>오른쪽 클릭</b>하면 고를 수 있습니다. 도구 줄 <b>보기 → 새 탭에 보여줄 폴더</b>에도 있습니다.</p>
<table>
<tr><th>선택</th><th>새 탭에 열리는 폴더</th></tr>
<tr><td>현재 폴더 (기본값)</td><td>지금 보고 있는 폴더를 하나 더 엽니다.</td></tr>
<tr><td>사용자 폴더</td><td><code>C:\\Users\\내이름</code></td></tr>
<tr><td>바탕 화면 · 문서</td><td>Windows의 바탕 화면 · 문서 폴더</td></tr>
<tr><td>지정 폴더</td><td>'다른 폴더 지정…'으로 골라 둔 폴더 (예: 자주 쓰는 공유 폴더)</td></tr>
</table>

<h2>여러 폴더를 한 번에 탭으로 열기</h2>
<p>도구 줄 <b>여러 경로 열기</b>를 누르고, 한 줄에 경로를 하나씩 적은 뒤 <b>새 탭으로 열기</b>를 누르면 각각 새 탭으로 열립니다. 메일이나 문서에 적힌 경로 여러 개를 한꺼번에 열 때 편합니다.</p>
<pre>C:\\업무\\2026
\\\\서버\\공유\\자료
D:\\사진</pre>

<h2>탭은 저장됩니다</h2>
<p>네칸을 닫을 때 열려 있던 칸, 탭, 선택한 탭이 저장되어 다음 실행 때 그대로 열립니다.</p>
""")

# ---------------------------------------------------------------- 05
page('05-tree.html', '폴더 트리와 즐겨찾기', '나무 모양 폴더 목록, 즐겨찾기, Windows 바로 가기 쓰는 법', f"""
<p class="lead">폴더 트리는 지금 폴더가 어디 아래에 있는지 보여 주고, 클릭 한 번으로 다른 폴더로 옮겨 가게 해 줍니다.</p>

<h2>트리 모양 고르기</h2>
<p>도구 줄 <b>폴더 트리</b> 버튼(또는 <b>보기 → 폴더 트리</b>)에서 고릅니다.</p>
<table>
<tr><th>선택</th><th>모습</th></tr>
<tr><td>공통 트리 (기본값)</td><td>창 맨 왼쪽에 트리 하나가 있고, 선택한 칸의 폴더를 따라 펼쳐집니다. 위쪽 제목에 지금 따라가는 칸 번호가 나옵니다.</td></tr>
<tr><td>칸별 트리</td><td>칸마다 왼쪽에 작은 트리가 하나씩 생깁니다. 칸이 넓을 때 좋습니다.</td></tr>
<tr><td>트리 끄기</td><td>트리를 숨기고 목록을 넓게 씁니다.</td></tr>
</table>
<p>트리와 목록 사이 경계선을 끌어 너비를 바꿀 수 있고, 바꾼 너비는 저장됩니다.</p>

<h2>트리에서 할 수 있는 일</h2>
<table>
<tr><th>동작</th><th>결과</th></tr>
<tr><td>폴더 클릭</td><td>선택한 칸(칸별 트리라면 그 칸)이 그 폴더로 이동합니다.</td></tr>
<tr><td>가운데 버튼 클릭</td><td>그 폴더를 새 탭으로 엽니다.</td></tr>
<tr><td>▸ 표시 클릭</td><td>이동하지 않고 하위 폴더만 펼쳐 봅니다.</td></tr>
<tr><td>오른쪽 클릭</td><td>열기 · 새 탭에서 열기 · 경로 복사 · 하위 폴더 새로 고침 · 트리 처음부터 다시 만들기</td></tr>
<tr><td>{k('Enter')}</td><td>트리에서 고른 폴더로 이동합니다.</td></tr>
</table>
<p>트리에는 숨김 · 시스템 폴더가 나오지 않습니다. 하위 폴더가 아주 많으면 앞쪽 3,000개까지만 보여 줍니다.</p>

<h2>트리 맨 위의 항목</h2>
<ul>
<li><b>바탕 화면 · 문서 · 사용자 폴더</b>: 자주 가는 기본 폴더입니다.</li>
<li><b>즐겨찾기</b>: 네칸에서 직접 추가한 폴더입니다.</li>
<li><b>Windows 바로 가기</b>: Windows 탐색기 왼쪽의 '빠른 액세스'(고정한 폴더와 자주 쓰는 폴더)를 그대로 불러옵니다. 탐색기에서 고정한 폴더가 여기에도 나옵니다.</li>
<li><b>드라이브</b>: C:, D: 같은 드라이브와 연결된 네트워크 드라이브입니다.</li>
</ul>

<h2>즐겨찾기</h2>
<ol class="steps">
<li>추가할 폴더를 선택한 칸에 엽니다.</li>
<li>도구 줄 <b>즐겨찾기 → 현재 폴더 즐겨찾기 추가</b>를 누릅니다. 이미 들어 있는 폴더라면 같은 자리에 <b>삭제</b>가 나옵니다.</li>
</ol>
<p>즐겨찾기 메뉴에서는 즐겨찾기 폴더, 바탕 화면 · 문서 · 사용자 폴더, Windows 바로 가기, 드라이브로 바로 이동할 수 있습니다. <b>새 탭으로 열기</b> 아래에서 고르면 새 탭으로 열립니다.</p>
""")

# ---------------------------------------------------------------- 06
page('06-files.html', '파일 작업', '복사 · 이동 · 이름 바꾸기 · 새 폴더 · 삭제', f"""
<p class="lead">파일 작업은 Windows 탐색기와 같은 방식으로 처리됩니다. 같은 이름이 있으면 Windows의 확인 창이 뜨고, 지운 파일은 휴지통으로 갑니다.</p>

<h2>복사와 이동</h2>
<table>
<tr><th>방법</th><th>어떻게</th></tr>
<tr><td>끌어다 놓기</td><td>파일을 다른 칸 목록으로 끌어다 놓으면 <b>복사</b>, <kbd>Shift</kbd>를 누른 채 놓으면 <b>이동</b>입니다. Windows 탐색기나 바탕 화면과도 서로 끌어다 놓을 수 있습니다.</td></tr>
<tr><td>복사 · 붙여넣기</td><td>{k('Ctrl','C')}(복사) 또는 {k('Ctrl','X')}(잘라내기) → 다른 칸 선택 → {k('Ctrl','V')}(붙여넣기). Windows 탐색기와 클립보드를 같이 씁니다.</td></tr>
<tr><td>다른 칸으로 보내기</td><td>파일 선택 → 도구 줄 <b>다른 칸 복사</b> 또는 <b>다른 칸 이동</b> → 보낼 칸(또는 즐겨찾기 폴더)을 고릅니다. 끌기 어려운 큰 목록에서 편합니다.</td></tr>
</table>

<h2>이름 바꾸기</h2>
<ol class="steps">
<li>파일을 고르고 <kbd>F2</kbd>를 누릅니다. (칸 버튼의 이름 바꾸기, 오른쪽 클릭 메뉴도 같습니다.)</li>
<li>목록의 이름 칸이 바로 고칠 수 있는 상태가 됩니다. 확장자(.xlsx 같은 뒷부분)를 뺀 이름만 선택되어 있어서 바로 입력하면 됩니다.</li>
<li><kbd>Enter</kbd>로 확정하고, <kbd>Esc</kbd>로 취소합니다.</li>
</ol>
<p>대문자 · 소문자만 바꾸는 것(report → Report)도 됩니다. 쓸 수 없는 글자가 있거나 같은 이름이 있으면 안내 창이 뜨고 원래 이름이 유지됩니다.</p>

<h2>새 폴더</h2>
<p>{k('Ctrl','Shift','N')} 또는 칸 버튼의 새 폴더를 누르면 '새 폴더'가 바로 만들어지고, 이름을 고칠 수 있는 상태가 됩니다. 이름을 입력하고 <kbd>Enter</kbd>를 누르세요. 같은 이름이 있으면 '새 폴더 (2)'처럼 번호가 붙습니다.</p>

<h2>삭제</h2>
<p><kbd>Delete</kbd>를 누르면 Windows 확인 창이 뜨고, 지운 항목은 <b>휴지통</b>으로 갑니다. 실수했다면 휴지통에서 되살릴 수 있습니다. (네트워크 공유 폴더처럼 휴지통이 없는 곳은 Windows가 바로 지운다고 알려 줍니다.)</p>

<h2>그 밖의 작업</h2>
<table>
<tr><th>작업</th><th>방법</th><th>설명</th></tr>
<tr><td>열기</td><td>두 번 클릭, <kbd>Enter</kbd></td><td>폴더는 그 칸에서 열고, 문서와 이미지(pdf · txt · csv · 오피스 · 한글 · 그림 파일)는 연결된 프로그램으로 엽니다. 프로그램(.exe 등)은 보안상 실행하지 않습니다.</td></tr>
<tr><td>바로가기(.lnk) 열기</td><td>두 번 클릭</td><td>폴더 바로가기는 그 폴더로 이동하고, 문서 · 이미지 바로가기는 대상 문서를 엽니다. 프로그램 바로가기와 실행 인수가 붙은 바로가기는 보안상 열지 않으니, <b>탐색기에서 위치 열기</b>로 Windows에서 여세요.</td></tr>
<tr><td>경로 복사</td><td>{k('Ctrl','Shift','C')}, 도구 줄</td><td>선택한 항목의 전체 경로를 복사합니다. 아무것도 고르지 않으면 지금 폴더 경로를 복사합니다.</td></tr>
<tr><td>속성</td><td>{k('Alt','Enter')}, 도구 줄</td><td>Windows 속성 창을 엽니다.</td></tr>
<tr><td>탐색기</td><td>도구 줄</td><td>지금 폴더를 Windows 탐색기로 엽니다.</td></tr>
<tr><td>탐색기에서 열기</td><td>오른쪽 클릭 메뉴</td><td>고른 폴더를 Windows 탐색기로 엽니다. 파일을 골랐으면 그 파일이 있는 폴더를 열고 파일을 선택해 둡니다. 아무것도 안 골랐으면 지금 폴더를 엽니다.</td></tr>
<tr><td>탐색기에서 위치 열기</td><td>오른쪽 클릭 메뉴</td><td>고른 항목(파일이든 폴더든)이 들어 있는 폴더를 Windows 탐색기로 열고 그 항목을 선택해 둡니다. 검색 결과에서도 됩니다.</td></tr>
<tr><td>위치 열기</td><td>오른쪽 클릭 메뉴</td><td>검색 결과에서 그 파일이 있는 폴더로 이동합니다.</td></tr>
<tr><td>오른쪽 클릭 메뉴</td><td>목록에서 오른쪽 클릭</td><td>위 작업을 모두 모아 둔 메뉴입니다.</td></tr>
</table>
<div class="box warn"><p>검색 결과 목록에서는 붙여넣기 · 새 폴더 · 이름 바꾸기 · 삭제 · 이동을 할 수 없습니다. 먼저 <b>위치 열기</b>로 실제 폴더를 연 다음 하세요.</p></div>
""")

# ---------------------------------------------------------------- 07
page('07-list.html', '목록 · 열 · 정렬 · 거르기', '보일 열 고르기, 정렬, 목록 거르기, 보기 방식', f"""
<p class="lead">목록에 어떤 정보를 보여 줄지, 어떤 순서로 보여 줄지 정할 수 있습니다.</p>

<h2>정렬</h2>
<ul>
<li>열 머리글(이름 · 형식 · 크기 …)을 클릭하면 그 기준으로 정렬합니다. 한 번 더 누르면 반대 순서입니다.</li>
<li>폴더는 항상 파일보다 위에 나옵니다.</li>
<li>이름 속 숫자는 Windows 탐색기처럼 수의 크기로 비교합니다. <code>파일1, 파일2, 파일10</code> 순서이고, <code>파일1, 파일10, 파일2</code>처럼 글자 순서로 섞이지 않습니다. 폴더 트리도 같습니다. 다른 열로 정렬할 때 값이 같은 항목끼리도 이 순서를 따릅니다.</li>
</ul>

<h2>보일 열 고르기</h2>
<ol class="steps">
<li>열 머리글을 <b>오른쪽 클릭</b>합니다. (도구 줄 <b>보기 → 표시할 열</b>에도 있습니다.)</li>
<li>보이게 할 열에 체크하고, 숨길 열은 체크를 풉니다.</li>
</ol>
<table>
<tr><th>열</th><th>내용</th></tr>
<tr><td>이름</td><td>파일 · 폴더 이름과 아이콘 (항상 보입니다)</td></tr>
<tr><td>형식</td><td>'Microsoft Excel 워크시트'처럼 Windows가 알려 주는 파일 종류</td></tr>
<tr><td>크기</td><td>파일 크기</td></tr>
<tr><td>수정 날짜 · 만든 날짜</td><td>마지막으로 고친 때 · 처음 만든 때</td></tr>
<tr><td>상위 폴더</td><td>그 항목이 들어 있는 폴더 (검색 결과에서 특히 쓸모 있습니다)</td></tr>
</table>
<ul>
<li>열 설정과 너비는 <b>네 칸 모두에 함께</b> 적용되고 저장됩니다.</li>
<li>숨긴 열로 정렬 중이었다면 이름 순서로 돌아갑니다.</li>
<li>처음 상태로 돌리려면 같은 메뉴의 <b>열 표시 · 너비 기본값으로</b>를 누릅니다.</li>
</ul>

<h2>목록 거르기 (필터)</h2>
<ul>
<li><kbd>F3</kbd>을 누르거나 칸의 필터 칸을 클릭하고 글자를 입력하면, 그 글자가 들어간 이름만 남습니다.</li>
<li>띄어 쓰면 여러 단어가 <b>모두</b> 들어간 이름만 남습니다. 예: <code>보고 2026</code> → '2026 보고서.xlsx'는 남고 '보고서.xlsx'는 숨겨집니다.</li>
<li>대문자 · 소문자는 구분하지 않습니다.</li>
<li><kbd>Enter</kbd>를 누르면 목록으로 넘어가고, <kbd>Esc</kbd>를 누르면 거르기를 지웁니다.</li>
<li>거르기는 지금 폴더 안에서만 동작합니다. 하위 폴더까지 찾으려면 <a href="08-search.html">하위 검색</a>을 쓰세요.</li>
</ul>

<h2>보기 방식</h2>
<p>도구 줄 <b>보기</b>에서 <b>자세히</b>(열이 있는 목록, 기본값) · <b>목록</b> · <b>작은 아이콘</b>을 고를 수 있습니다. 선택한 칸에 적용됩니다.</p>
""")

# ---------------------------------------------------------------- 08
page('08-search.html', '검색과 FindAll', '네 가지 찾기 방법과 FindAll 창 쓰는 법', f"""
<p class="lead">위쪽 검색칸에 찾을 말을 넣고, 상황에 맞는 버튼을 누릅니다.</p>

<h2>네 가지 찾기 방법</h2>
<table>
<tr><th>버튼</th><th>단축키</th><th>어디서 찾나</th><th>이럴 때</th></tr>
<tr><td><b>하위 검색</b></td><td>{k('Ctrl','Shift','F')}</td><td>선택한 칸의 지금 폴더와 그 아래 모든 폴더를 직접 뒤집니다.</td><td>폴더 범위가 분명할 때. 색인이 없어도 됩니다.</td></tr>
<tr><td><b>색인</b></td><td>{k('Ctrl','F')}</td><td>FindAll 창이 미리 만들어 둔 색인(파일 목록)에서 찾습니다.</td><td>드라이브 전체에서 아주 빠르게 찾을 때. 색인이 있어야 합니다.</td></tr>
<tr><td><b>FindAll 창</b></td><td>{k('F4')}</td><td>확장자 · 기간 · 범위 같은 조건을 정해 찾는 별도 창입니다. 색인도 이 창이 만듭니다.</td><td>조건을 자세히 걸어 찾거나, 색인을 만들거나, 결과를 파일로 내보낼 때.</td></tr>
<tr><td><b>윈도우 검색</b></td><td>{k('Ctrl','Shift','E')}</td><td>Windows 탐색기의 검색으로 넘깁니다.</td><td>파일 내용까지 찾는 Windows 검색을 쓰고 싶을 때.</td></tr>
</table>
<ul>
<li>검색 결과는 선택한 칸에 목록으로 나옵니다. 결과에서 폴더는 열리고, 파일을 두 번 클릭하면 그 파일이 있는 폴더로 이동합니다.</li>
<li>검색 중에 <kbd>Esc</kbd>를 누르면 검색을 멈추고, 결과 화면에서 <kbd>Esc</kbd>를 누르면 원래 폴더 목록으로 돌아갑니다.</li>
<li>칸의 필터 칸에 글자를 넣은 직후에 찾기 버튼을 누르면, 위쪽 검색칸 대신 그 글자로 찾습니다.</li>
</ul>

<h2>색인이란</h2>
<p>색인은 드라이브의 파일 이름을 미리 모아 둔 목록입니다. 색인은 <b>FindAll 창</b>이 만들고, 네칸의 <b>색인</b> 버튼은 그 색인을 읽기만 합니다. FindAll은 네칸 파일 안에 함께 들어 있어서 따로 설치할 것이 없습니다.</p>

<h2>처음 색인 만들기 (한 번만)</h2>
<ol class="steps">
<li><kbd>F4</kbd>를 누르거나 위쪽 <b>FindAll 창</b> 버튼을 누릅니다. 별도 창이라 처음에는 뜨기까지 몇 초 걸립니다.</li>
<li>처음 열면 이 컴퓨터의 드라이브가 모두 검색 범위로 잡히고, 색인이 배경에서 만들어집니다. 진행 상황은 창 아래쪽에 나옵니다. 그동안에도 검색할 수 있습니다. (자동 방식에서는 색인이 없는 곳을 직접 뒤져서 찾습니다.)</li>
<li>색인은 <b>FindAll 창이 열려 있는 동안에만</b> 만들어집니다. 다 될 때까지 창을 닫지 말고 최소화해 두세요. 도중에 닫으면 만들던 것은 버리고, 다음에 FindAll 창을 열 때 다시 만듭니다. (이미 만든 색인은 그대로 남습니다.)</li>
<li>다 만든 뒤에는 FindAll 창을 닫아도 네칸의 <b>색인</b>(<kbd>Ctrl</kbd>+<kbd>F</kbd>)으로 바로 찾을 수 있습니다. 색인이 오래되면(기본 4시간) FindAll 창이 열려 있을 때 알아서 새로 만듭니다.</li>
</ol>

<h2>색인을 늘 새것으로 두기 (선택)</h2>
<p>색인은 FindAll 창이 열려 있을 때만 새로 고쳐집니다. 신경 쓰지 않고 늘 새것으로 두려면 위쪽 <b>보기 → FindAll 창을 네칸과 함께 열기 (최소화 · 색인 갱신용)</b>를 켜세요. 네칸을 켤 때마다 FindAll이 작업 표시줄에 최소화된 채로 함께 열립니다. 켜는 순간에도 바로 하나 띄웁니다.</p>
<ul>
<li>FindAll이 따로 떠 있는 만큼 메모리를 조금 더 씁니다. 필요 없으면 같은 메뉴를 다시 눌러 끄세요.</li>
<li>네칸을 닫아도 FindAll은 닫히지 않습니다. 퇴근할 때는 FindAll 창도 닫으세요.</li>
</ul>
<div class="box warn">
<p><b>네트워크 드라이브가 크면 첫 색인이 오래 걸릴 수 있습니다.</b> 필요 없는 드라이브는 FindAll 창 왼쪽 아래 <b>범위 설정 (이름·우선순위·색인)…</b>에서 색인을 끄거나 우선순위를 낮추세요.</p>
</div>

<h2>FindAll 창</h2>
<table>
<tr><th>부분</th><th>쓰는 법</th></tr>
<tr><td>검색어</td><td>띄어 쓰면 모든 단어가 들어간 것(그리고), <code>"정확한 구문"</code>, <code>OR</code>(또는), <code>-제외할말</code>을 쓸 수 있습니다. <kbd>Enter</kbd>로 검색합니다.</td></tr>
<tr><td>왼쪽 검색 범위</td><td>드라이브와 등록한 폴더 목록입니다. 체크한 곳에서 찾습니다. (+)로 하위 폴더를 펼쳐 일부만 체크할 수 있습니다. <b>경로 추가</b> · <b>경로 삭제</b>로 범위를 넣고 빼고, <b>색인 갱신</b>으로 색인을 지금 새로 만듭니다.</td></tr>
<tr><td>경로</td><td>폴더 이름 일부나 전체 경로를 적으면 그 폴더 안에서만 찾습니다. <b>폴더 선택</b>으로 골라도 됩니다. 비워 두면 왼쪽에서 체크한 범위를 찾습니다. 네칸에서 <kbd>F4</kbd>로 열면 그때 보던 폴더가 경로 칸 목록(▼)에 들어가 있습니다.</td></tr>
<tr><td>파일 · 폴더 · 전체</td><td>파일만, 폴더만, 둘 다 중에서 고릅니다.</td></tr>
<tr><td>확장자 · 최대 · 기간</td><td>확장자(예: xlsx), 최대 결과 수, 수정한 기간으로 좁힙니다.</td></tr>
<tr><td>자동 · 색인 · 실시간</td><td>자동: 색인이 있는 곳은 색인으로, 없는 곳은 직접 찾습니다. 색인: 색인이 있는 곳만(가장 빠름). 실시간: 직접 뒤집니다(가장 최신, 느림).</td></tr>
<tr><td>결과 목록</td><td>이름 · 수정일 · 만든 날짜 · 크기(KB) · 경로가 나옵니다. 열 머리글을 누르면 그 열로 정렬합니다.</td></tr>
<tr><td>결과 내 필터</td><td>나온 결과를 다시 거릅니다.</td></tr>
<tr><td>내보내기</td><td>결과를 CSV(엑셀에서 열리는 쉼표 구분 파일)로 저장합니다.</td></tr>
<tr><td>결과 두 번 클릭</td><td>네칸에서 연 FindAll 창이면, 네칸의 선택한 칸이 그 파일의 위치로 이동합니다. FindAll만 따로 실행했다면 파일을 엽니다.</td></tr>
<tr><td>결과 오른쪽 클릭</td><td>열기 · <b>네칸에서 위치 열기</b> · 탐색기에서 위치 열기 · 경로 복사 · 이 폴더에서 다시 검색 · 이 폴더를 검색 범위로 저장. (네칸에서 위치 열기는 네칸이 켜져 있을 때만 누를 수 있습니다.)</td></tr>
</table>
<p>창 아래쪽에는 고른 범위의 색인 상태와 '검색 수준'(지금 색인으로 바로 찾을 수 있는 비율)이 표시됩니다.</p>
<ul>
<li>FindAll 창은 하나만 뜹니다. 이미 열려 있을 때 <kbd>F4</kbd>를 누르면 그 창이 앞으로 오고, 네칸 검색칸의 글자로 바로 찾습니다.</li>
<li>네칸을 닫아도 FindAll 창은 그대로 쓸 수 있습니다.</li>
<li>색인에는 만든 날짜도 들어 있어서, 네칸의 <b>색인</b> 검색 결과에서도 <b>만든 날짜</b> 열을 볼 수 있습니다. 2.9.2 이하에서 바꾼 경우에는 FindAll 창을 처음 열 때 색인을 한 번 새로 만들고, 그 전까지 색인 결과의 만든 날짜는 비어 있습니다.</li>
<li>네칸이 꺼내 둔 <code>%LOCALAPPDATA%\\NeKan\\FindAll.ps1</code>은 FindAll 단독 실행 파일과 같습니다. FindAll만 쓰고 싶은 분은 이 파일을 실행해도 됩니다.</li>
</ul>
""")

# ---------------------------------------------------------------- 09
page('09-keys.html', '단축키와 마우스', '모든 단축키와 마우스 동작 한눈에 보기', f"""
<p class="lead">인쇄해서 옆에 두고 쓰기 좋게 한 쪽에 모았습니다. (브라우저에서 <kbd>Ctrl</kbd>+<kbd>P</kbd>로 인쇄하면 메뉴는 빠지고 내용만 나옵니다.)</p>

<h2>칸 · 이동</h2>
<table>
<tr><th>키</th><th>하는 일</th></tr>
<tr><td class="k">{k('Alt','1')} ~ {k('Alt','4')}</td><td>1~4번 칸 고르기</td></tr>
<tr><td class="k">{k('F6')}</td><td>다음 칸으로</td></tr>
<tr><td class="k">{k('Ctrl','L')} 또는 {k('Alt','D')}</td><td>주소창으로 가기</td></tr>
<tr><td class="k">{k('Alt','←')} / {k('Alt','→')}</td><td>뒤로 / 앞으로</td></tr>
<tr><td class="k">{k('Alt','↑')} 또는 {k('Backspace')}</td><td>상위 폴더</td></tr>
<tr><td class="k">{k('F5')}</td><td>새로 고침</td></tr>
</table>

<h2>탭</h2>
<table>
<tr><th>키</th><th>하는 일</th></tr>
<tr><td class="k">{k('Ctrl','T')}</td><td>새 탭</td></tr>
<tr><td class="k">{k('Ctrl','W')}</td><td>탭 닫기</td></tr>
<tr><td class="k">{k('Ctrl','Shift','T')}</td><td>이 칸에서 방금 닫은 탭 다시 열기</td></tr>
<tr><td class="k">{k('Ctrl','Tab')} / {k('Ctrl','Shift','Tab')}</td><td>다음 탭 / 이전 탭</td></tr>
<tr><td class="k">{k('Ctrl','Enter')}</td><td>고른 폴더를 새 탭으로 열기</td></tr>
</table>

<h2>파일</h2>
<table>
<tr><th>키</th><th>하는 일</th></tr>
<tr><td class="k">{k('Enter')}</td><td>열기</td></tr>
<tr><td class="k">{k('Ctrl','A')}</td><td>전체 선택</td></tr>
<tr><td class="k">{k('Ctrl','C')} / {k('Ctrl','X')} / {k('Ctrl','V')}</td><td>복사 / 잘라내기 / 붙여넣기</td></tr>
<tr><td class="k">{k('Ctrl','Shift','N')}</td><td>새 폴더</td></tr>
<tr><td class="k">{k('F2')}</td><td>이름 바꾸기 (목록에서 바로)</td></tr>
<tr><td class="k">{k('Delete')}</td><td>삭제 (휴지통)</td></tr>
<tr><td class="k">{k('Ctrl','Shift','C')}</td><td>경로 복사</td></tr>
<tr><td class="k">{k('Alt','Enter')}</td><td>속성</td></tr>
</table>

<h2>찾기 · 거르기</h2>
<table>
<tr><th>키</th><th>하는 일</th></tr>
<tr><td class="k">{k('F3')}</td><td>목록 거르기 칸으로</td></tr>
<tr><td class="k">{k('Ctrl','Shift','F')}</td><td>하위 검색 (현재 폴더와 그 아래)</td></tr>
<tr><td class="k">{k('Ctrl','F')}</td><td>색인 검색</td></tr>
<tr><td class="k">{k('F4')}</td><td>FindAll 창 열기 (이미 열려 있으면 앞으로 가져와 검색어 넘기기)</td></tr>
<tr><td class="k">{k('Ctrl','Shift','E')}</td><td>Windows 탐색기 검색</td></tr>
<tr><td class="k">{k('Esc')}</td><td>검색 멈춤 → 거르기 지움 → 검색 결과에서 원래 폴더로 (상황에 따라 차례로)</td></tr>
</table>

<h2>도움말</h2>
<table>
<tr><th>키</th><th>하는 일</th></tr>
<tr><td class="k">{k('F1')}</td><td>빠른 도움말 창 열기. 빠른 도움말 창에서 한 번 더 누르면 이 자세한 도움말이 열립니다.</td></tr>
</table>

<h2>마우스</h2>
<table>
<tr><th>동작</th><th>하는 일</th></tr>
<tr><td>두 번 클릭</td><td>열기</td></tr>
<tr><td>가운데 버튼으로 폴더 클릭</td><td>새 탭으로 열기</td></tr>
<tr><td>가운데 버튼으로 탭 클릭</td><td>탭 닫기</td></tr>
<tr><td>탭 줄 빈 곳 클릭 / 오른쪽 클릭</td><td>새 탭 / 새 탭에 보여줄 폴더 고르기</td></tr>
<tr><td>마우스 옆 버튼(뒤로 · 앞으로)</td><td>뒤로 / 앞으로</td></tr>
<tr><td>끌어다 놓기 / <kbd>Shift</kbd>를 누른 채 놓기</td><td>복사 / 이동</td></tr>
<tr><td>열 머리글 클릭 / 오른쪽 클릭</td><td>정렬 / 보일 열 고르기</td></tr>
<tr><td>목록 오른쪽 클릭</td><td>파일 작업 메뉴</td></tr>
<tr><td>칸 경계선 끌기</td><td>칸 크기 조절 (배치마다 저장)</td></tr>
<tr><td>숫자 버튼 오른쪽 클릭, ▾ 버튼</td><td>배치 모양 고르기</td></tr>
</table>
""")

# ---------------------------------------------------------------- 10
page('10-settings.html', '설정 저장과 초기화', '무엇이 어디에 저장되는지, 처음 상태로 돌리는 법', f"""
<p class="lead">네칸의 설정은 따로 저장 버튼이 없습니다. 바꾸는 즉시, 또는 창을 닫을 때 자동으로 저장됩니다.</p>

<h2>저장되는 것</h2>
<ul>
<li>칸 수와 배치, 배치별 칸 크기</li>
<li>칸마다 열린 탭과 선택한 탭, 선택한 칸</li>
<li>폴더 트리 모양과 너비, 새 탭에 보여줄 폴더</li>
<li>보일 열과 열 너비</li>
<li>즐겨찾기</li>
<li>빠른 도움말을 이미 보았는지 여부 (처음 한 번만 자동으로 뜨게)</li>
</ul>

<h2>저장 위치</h2>
<p>설정은 프로그램 폴더가 아니라 <b>사용자 계정</b>에 저장됩니다. 그래서 파일을 옮기거나 새 버전으로 바꿔도 설정이 이어집니다.</p>
<table>
<tr><th>파일</th><th>내용</th></tr>
<tr><td><code>%LOCALAPPDATA%\\NeKan\\session.json</code></td><td>칸 · 탭 · 배치 · 트리 · 열 설정, FindAll 함께 열기</td></tr>
<tr><td><code>%LOCALAPPDATA%\\NeKan\\favorites.json</code></td><td>즐겨찾기 목록</td></tr>
<tr><td><code>%LOCALAPPDATA%\\NeKan\\NeKan.ico</code></td><td>작업 표시줄 · 바로 가기 아이콘 (지워도 다시 만들어집니다)</td></tr>
<tr><td><code>%LOCALAPPDATA%\\NeKan\\help\\</code></td><td>자세한 도움말을 열 때 풀어 놓는 문서 (지워도 다시 만들어집니다)</td></tr>
<tr><td><code>%LOCALAPPDATA%\\NeKan\\FindAll.ps1</code></td><td>네칸 안에 든 FindAll을 꺼내 둔 파일 (F4를 누를 때마다 확인해 다시 만듭니다)</td></tr>
<tr><td><code>%LOCALAPPDATA%\\NeKan\\link\\</code></td><td>네칸과 FindAll이 주고받는 짧은 요청 파일 (지워도 됩니다)</td></tr>
<tr><td><code>%LOCALAPPDATA%\\findall\\</code></td><td>FindAll 색인과 검색 범위 설정 (FindAll 창이 만든 것)</td></tr>
</table>
<p><code>%LOCALAPPDATA%</code>는 보통 <code>C:\\Users\\내이름\\AppData\\Local</code>입니다. Windows 탐색기 주소창(또는 시작 → 실행)에 <code>%LOCALAPPDATA%\\NeKan</code>을 그대로 넣으면 바로 열립니다. 네칸 주소창에는 실제 경로(C:\\Users\\…)를 넣어야 합니다.</p>

<h2>처음 상태로 돌리기</h2>
<ol class="steps">
<li>네칸을 닫습니다.</li>
<li><code>%LOCALAPPDATA%\\NeKan</code> 폴더를 엽니다.</li>
<li><code>session.json</code>을 지웁니다. (즐겨찾기도 지우려면 <code>favorites.json</code>도 지웁니다.)</li>
<li>네칸을 다시 실행하면 처음 설치한 상태로 열리고, 빠른 도움말도 다시 뜹니다.</li>
</ol>
<div class="box"><p>설정 파일이 손상되어 읽을 수 없을 때는 네칸이 기본 설정으로 시작하고 알림 줄에 안내를 띄웁니다. 직접 지우지 않아도 됩니다.</p></div>

<h2>다른 컴퓨터로 옮기기</h2>
<p>네칸 파일을 복사하고, 설정까지 옮기려면 위의 <code>session.json</code>과 <code>favorites.json</code>도 새 컴퓨터의 같은 위치에 복사합니다. 새 컴퓨터에 없는 드라이브나 폴더를 가리키던 탭은 열리지 않으니 닫거나 다른 폴더로 옮기면 됩니다.</p>
""")

# ---------------------------------------------------------------- 11
page('11-trouble.html', '문제 해결', '실행이 안 될 때, 이상하게 동작할 때', f"""
<p class="lead">아래에서 증상을 찾아보세요. 해결이 안 되면 아래 '자체 점검' 결과 화면을 사진으로 찍어 파일을 보내 준 분께 전달해 주세요.</p>

<h2>명령으로 실행하기 · 자체 점검</h2>
<p>'PowerShell에서 실행' 메뉴가 안 되거나, 원인을 확인하고 싶을 때 씁니다.</p>
<ol class="steps">
<li>NeKan 파일이 있는 폴더를 탐색기로 엽니다.</li>
<li>탐색기 주소창을 클릭해 <code>powershell</code>을 입력하고 <kbd>Enter</kbd>를 누릅니다. 그 폴더에서 파란(또는 검은) PowerShell 창이 열립니다.</li>
<li>아래 명령 중 하나를 붙여 넣고 <kbd>Enter</kbd>를 누릅니다. 파일 이름이 다르면 <code>NeKan-v{VERSION}.ps1</code> 부분을 실제 이름으로 바꿉니다.</li>
</ol>
<table>
<tr><th>목적</th><th>명령</th></tr>
<tr><td>실행</td><td><code>powershell -NoProfile -STA -ExecutionPolicy Bypass -File .\\NeKan-v{VERSION}.ps1</code></td></tr>
<tr><td>자체 점검</td><td><code>powershell -NoProfile -STA -ExecutionPolicy Bypass -File .\\NeKan-v{VERSION}.ps1 -SelfTest</code></td></tr>
</table>
<p>자체 점검은 설정을 바꾸거나 폴더를 읽지 않으니 안심하고 실행해도 됩니다. <b>'네칸 자체 점검에 성공했습니다'</b>가 나오면 이 컴퓨터에서 네칸이 정상 동작합니다. 빨간 오류 글자가 나오면 그 내용이 원인입니다.</p>

<h2>증상별 해결</h2>
<table>
<tr><th>증상</th><th>원인과 해결</th></tr>
<tr><td>'PowerShell에서 실행' 메뉴가 없음</td><td>확장자가 .txt 그대로인지 확인합니다. Windows 11은 <b>더 많은 옵션 표시</b> 안에 있습니다. 그래도 없으면 위의 '명령으로 실행하기'를 씁니다.</td></tr>
<tr><td>확장자(.txt)가 안 보임</td><td>탐색기 <b>보기 → 표시 → 파일 확장명</b>을 켭니다. (Windows 10은 <b>보기</b> 탭의 <b>파일 확장명</b> 체크)</td></tr>
<tr><td>파란 창이 잠깐 떴다 사라지고 네칸이 안 뜸</td><td>위의 '자체 점검' 명령을 실행해 오류 내용을 확인합니다. 시작 중 오류가 나면 네칸이 오류 창을 띄우기도 하니, 그 창을 사진으로 찍어 두세요.</td></tr>
<tr><td>'이 시스템에서 스크립트를 실행할 수 없으므로…' (실행 정책 오류)</td><td>회사 보안 정책(그룹 정책)이 PowerShell 스크립트 실행을 막은 경우입니다. 개인이 바꿀 수 없으니 전산 담당자에게 문의하세요.</td></tr>
<tr><td>'전체 언어 모드가 필요합니다'</td><td>보안 프로그램이 PowerShell 기능을 제한한 경우입니다. 전산 담당자에게 문의하세요.</td></tr>
<tr><td>'STA 모드가 필요합니다'</td><td>명령에 <code>-STA</code>가 빠졌을 때 나옵니다. 위의 명령을 그대로 쓰세요.</td></tr>
<tr><td>'네칸이 이미 실행 중입니다'</td><td>네칸은 하나만 실행됩니다. 작업 표시줄에서 이미 열린 네칸 창을 찾으세요. 창이 안 보이면 작업 관리자에서 Windows PowerShell을 끝낸 뒤 다시 실행합니다.</td></tr>
<tr><td>바탕 화면 아이콘을 눌러도 안 뜸</td><td>파일을 옮기거나 이름을 바꾼 경우입니다. 파일을 직접 실행한 뒤 빠른 도움말(<kbd>F1</kbd>)의 <b>바탕 화면 바로 가기</b>를 다시 누릅니다.</td></tr>
<tr><td>'바로 가기를 만들 수 없습니다 · 확장자가 .ps1이어야'</td><td>파일 확장자를 .ps1로 바꾼 뒤 다시 실행하고 만듭니다.</td></tr>
<tr><td>네칸 뒤에 파란 PowerShell 창이 계속 남음</td><td>2.7 이하 버전에서 'PowerShell에서 실행'으로 띄운 경우입니다. 새 버전을 쓰거나 바탕 화면 아이콘으로 실행하세요. 그 창을 닫으면 네칸도 꺼집니다.</td></tr>
<tr><td>아이콘이 안 나오고 모두 같은 그림</td><td>보안 정책으로 일부 기능(Add-Type, 프로그램 안에서 C# 코드를 불러오는 기능)이 막힌 경우입니다. 아이콘만 단순해지고 다른 기능은 그대로 쓸 수 있습니다.</td></tr>
<tr><td>네트워크 폴더가 느리거나 '불러오는 중'에서 오래 멈춤</td><td>네트워크 상태 문제일 수 있습니다. 다른 칸은 계속 쓸 수 있습니다. <kbd>F5</kbd>로 다시 시도하거나 탭을 닫으세요.</td></tr>
<tr><td>Windows 바로 가기가 트리에 안 나옴</td><td>Windows 탐색기의 빠른 액세스를 읽지 못한 경우입니다. 트리를 오른쪽 클릭 → <b>트리 처음부터 다시 만들기</b>를 누르세요.</td></tr>
<tr><td>바로가기를 두 번 클릭해도 안 열림</td><td>네칸은 보안상 폴더 · 문서 · 이미지 바로가기만 엽니다. 프로그램 바로가기, 실행 인수가 붙은 바로가기, 대상 경로가 없는 특수 바로가기(설치 프로그램 · 제어판 등)는 오른쪽 클릭 → <b>탐색기에서 위치 열기</b>로 Windows 탐색기에서 여세요. 하단 알림 줄에 열지 않은 이유가 나옵니다.</td></tr>
<tr><td>열 머리글 오른쪽 클릭에서 파일 메뉴가 뜸</td><td>도구 줄 <b>보기 → 표시할 열</b>을 쓰세요. 같은 기능입니다.</td></tr>
<tr><td>색인 검색 결과가 없음 · '아직 FindAll 색인이 없습니다'</td><td>색인을 아직 만들지 않았습니다. <kbd>F4</kbd>로 FindAll 창을 열어 두면 배경에서 만듭니다. 급하면 <b>하위 검색</b>을 쓰세요. → <a href="08-search.html">검색과 FindAll</a></td></tr>
<tr><td><kbd>F4</kbd>를 눌러도 FindAll 창이 안 뜸 · 'FindAll 창이 15초 안에 뜨지 않았습니다' · '시작되자마자 끝났습니다'</td><td>보안 정책이 네칸에서 PowerShell을 새로 띄우는 것을 막았을 수 있습니다. 이때도 FindAll은 따로 쓸 수 있습니다. <code>%LOCALAPPDATA%\\NeKan\\FindAll.ps1</code>을 오른쪽 클릭 → <b>PowerShell에서 실행</b>으로 띄워 쓰세요. 그렇게 해도 안 뜨면 나오는 오류 문구를 확인하세요.</td></tr>
<tr><td>FindAll을 닫으려는데 '색인이 진행 중입니다'</td><td>색인을 만드는 중입니다. <b>아니요</b>를 누르고 창을 최소화해 두면 계속 만듭니다. 닫아도 이미 만든 색인은 남고, 만들던 것은 다음에 열 때 다시 만듭니다.</td></tr>
<tr><td>색인 결과의 만든 날짜가 비어 있음</td><td>예전 형식의 색인입니다. FindAll 창을 열어 두면 색인을 새 형식으로 다시 만들고, 그 뒤에는 채워집니다.</td></tr>
<tr><td>예전 FindAll이 '색인 손상'이라며 색인을 다시 만듦</td><td>2.9.3부터 든 FindAll(vF9.4)은 색인을 새 형식으로 만들어서, 예전 FindAll은 읽지 못합니다. 따로 쓰던 FindAll 파일도 새 버전으로 바꾸세요.</td></tr>
<tr><td>FindAll 결과를 두 번 클릭했더니 파일이 열림</td><td>FindAll을 따로 실행한 경우입니다. 결과를 오른쪽 클릭 → <b>네칸에서 위치 열기</b>를 쓰세요. (네칸이 켜져 있어야 합니다.)</td></tr>
<tr><td>화면 배치가 꼬였거나 처음 상태로 돌리고 싶음</td><td><a href="10-settings.html">설정 저장과 초기화</a>를 따라 session.json을 지웁니다.</td></tr>
<tr><td>자세한 도움말이 안 열림</td><td>네칸이 도움말을 <code>%LOCALAPPDATA%\\NeKan\\help</code>에 풀어 놓고 브라우저로 엽니다. 브라우저가 안 뜨면 그 폴더의 <code>index.html</code>을 직접 두 번 클릭하세요.</td></tr>
</table>

<h2>오류를 알릴 때 같이 보내면 좋은 것</h2>
<ul>
<li>자체 점검 결과 화면 또는 오류 창 사진</li>
<li>알림 줄(창 맨 아래)에 나온 문장</li>
<li>무엇을 했을 때 생겼는지 (예: '공유 폴더를 2번 칸으로 끌었을 때')</li>
<li>Windows 버전 (시작 → 설정 → 시스템 → 정보)</li>
</ul>
""")

# ---------------------------------------------------------------- index
INDEX_BODY = f"""
<h1>네칸 도움말</h1>
<p class="lead">네칸(NeKan)은 한 창에 폴더를 최대 4칸까지 나란히 띄워 놓고 살펴보고, 복사하고, 옮기는 파일 탐색기입니다.</p>

<div class="box ok">
<p><b>처음이라면 이것만 읽어도 됩니다</b></p>
<p>1. 받은 파일의 확장자를 .ps1로 바꾸고, 오른쪽 클릭 → <b>PowerShell에서 실행</b>을 누릅니다. (자세히: <a href="01-start.html">설치와 실행</a>)</p>
<p>2. 위쪽 <b>1 · 2 · 3 · 4</b> 버튼으로 칸 수를 고릅니다.</p>
<p>3. 칸을 클릭해 고르고, 주소창에 경로를 넣거나 왼쪽 폴더 트리에서 폴더를 클릭합니다.</p>
<p>4. 파일을 다른 칸으로 끌어다 놓으면 복사, <kbd>Shift</kbd>를 누른 채 놓으면 이동입니다.</p>
<p>5. 막히면 <kbd>F1</kbd>을 누르세요. 빠른 도움말이 뜹니다.</p>
</div>

<h2>주제별 설명서</h2>
<div class="cards">
{{cards}}
</div>

<h2>이 도움말 보는 법</h2>
<ul>
<li>네칸에서 <kbd>F1</kbd> → 빠른 도움말 창의 <b>자세한 도움말 열기</b>를 누르면 이 쪽이 열립니다.</li>
<li>설명서는 네칸 파일 안에 들어 있어 따로 받을 파일이 없고, 인터넷 연결도 필요 없습니다. 열 때마다 <code>%LOCALAPPDATA%\\NeKan\\help</code>에 풀어 놓고 브라우저로 엽니다.</li>
<li>각 쪽 아래의 '이전 · 다음'으로 차례대로 읽을 수 있습니다.</li>
</ul>
<p style="color:#666;font-size:13px">네칸 {VERSION} 기준 설명서입니다.</p>
"""

def nav_toc(current):
    items = []
    for f, t, s, b in PAGES:
        cls = ' class="on"' if f == current else ''
        items.append(f'<li{cls}><a href="{f}">{t}</a></li>')
    return '<aside class="toc"><b>차례</b><ol>' + ''.join(items) + '</ol><p style="margin-top:14px"><a href="index.html">← 도움말 첫 쪽</a></p></aside>'

def wrap(file, title, inner):
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} · 네칸 도움말</title>
<link rel="stylesheet" href="style.css">
</head>
<body>
<header class="top"><a class="brand" href="index.html">네칸 NeKan 도움말</a><span class="ver">버전 {VERSION}</span>
<nav><a href="index.html">첫 쪽</a><a href="01-start.html">시작하기</a><a href="09-keys.html">단축키</a><a href="11-trouble.html">문제 해결</a></nav></header>
<div class="wrap">
{nav_toc(file)}
<main>
{inner}
</main>
</div>
</body>
</html>
"""

def write(name, text):
    data = text.replace('\r\n', '\n').replace('\n', '\r\n').encode('utf-8')
    with open(os.path.join(HELP, name), 'wb') as fh:
        fh.write(data)

write('style.css', CSS.strip() + '\n')
cards = '\n'.join(f'<a class="card" href="{f}"><b>{i+1}. {t}</b><span>{s}</span></a>' for i, (f, t, s, b) in enumerate(PAGES))
write('index.html', wrap('index.html', '첫 쪽', INDEX_BODY.replace('{cards}', cards)))
for i, (f, t, s, b) in enumerate(PAGES):
    prev = PAGES[i-1] if i > 0 else None
    nxt = PAGES[i+1] if i + 1 < len(PAGES) else None
    pl = f'<a href="{prev[0]}">← {prev[1]}</a>' if prev else '<a href="index.html">← 첫 쪽</a>'
    nl = f'<a href="{nxt[0]}">{nxt[1]} →</a>' if nxt else '<a href="index.html">첫 쪽으로 →</a>'
    inner = f'<h1>{i+1}. {t}</h1>\n' + b.strip() + f'\n<footer class="pager">{pl}{nl}</footer>'
    write(f, wrap(f, t, inner))
print('pages', len(PAGES) + 1)
