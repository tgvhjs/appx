#requires -Version 5.1
# 네칸 v2.9.5 | 여러 폴더를 한 창에서 살펴보는 Windows 탐색기
# -SelfTest 옵션은 설정을 저장하거나 폴더를 조회하지 않고 화면 구성을 점검합니다.
#
# ──────────────────────────────────────────────────────────────
#  이 파일을 받은 분께 · 실행 방법 (설치 과정 없음)
# ──────────────────────────────────────────────────────────────
#  1. 파일 이름 끝의 .txt를 .ps1로 바꿉니다.  예) NeKan-v2.9.5.txt → NeKan-v2.9.5.ps1
#     확장자가 안 보이면 탐색기 위쪽 '보기' → '표시' → '파일 확장명'을 켭니다.
#     (Windows 10은 '보기' 탭의 '파일 확장명' 체크)
#  2. 받은 파일을 오른쪽 클릭 → 속성 → 아래쪽 '차단 해제'가 있으면 체크 → 확인
#  3. 파일을 오른쪽 클릭 → 'PowerShell에서 실행'
#     (Windows 11은 '더 많은 옵션 표시' 안에 있습니다.)
#  4. 처음 실행하면 빠른 도움말이 뜹니다. 도움말 창의 '바탕 화면 바로 가기'를
#     한 번 누르면, 다음부터는 바탕 화면 아이콘으로 실행할 수 있습니다.
#  도움말: 실행 뒤 F1 키 또는 위쪽 '도움말' 버튼 (자세한 설명서도 이 파일 안에 들어 있습니다)
#  FindAll(드라이브 전체 색인 검색)도 이 파일 안에 들어 있습니다. 네칸에서 F4 를 누르면 별도 창으로 뜨고,
#  색인이 없으면 그 창이 열려 있는 동안 배경에서 만듭니다. (꺼낸 파일: %LOCALAPPDATA%\NeKan\FindAll.ps1)
# ──────────────────────────────────────────────────────────────
#
param([switch]$SelfTest)
$script:NKScriptPath = $PSCommandPath

$ErrorActionPreference = 'Stop'
if ($ExecutionContext.SessionState.LanguageMode -ne 'FullLanguage') {
    throw '네칸은 전체 언어 모드가 필요합니다. 조직의 실행 정책을 확인하세요.'
}
if ($env:OS -ne 'Windows_NT') { throw '네칸은 Windows에서 실행할 수 있습니다.' }
if ([Threading.Thread]::CurrentThread.ApartmentState -ne 'STA') {
    throw '네칸은 STA 모드가 필요합니다. Windows PowerShell을 -STA 옵션으로 실행하세요.'
}
try {
    Add-Type -AssemblyName System.Drawing, System.Windows.Forms, Microsoft.VisualBasic
    [System.Windows.Forms.Application]::EnableVisualStyles()
} catch {
    throw "Windows 화면 구성 요소를 불러올 수 없습니다. $($_.Exception.Message)"
}

# State.ps1
function ConvertTo-NKPath {
    param([string]$Path)
    $p = $Path.Trim()
    if ($p.Length -ge 2 -and $p[0] -in @('"', "'") -and $p[0] -eq $p[-1]) {
        $p = $p.Substring(1, $p.Length - 2)
    }
    $p = $p.Replace('/', '\')
    if ($p -cmatch '^[a-zA-Z]:\\') {
        $root = $p.Substring(0,3).ToUpperInvariant()
        $rest = $p.Substring(3)
    } elseif ($p -match '^\\\\([^\\]+)\\([^\\]+)(?:\\(.*))?\z') {
        $server = $Matches[1]
        $share = $Matches[2]
        $rest = $Matches[3]
        if ($server -match '[\s@:<>"|?*\x00-\x1f]|\.$' -or
            $share -match '[:<>"|?*\x00-\x1f]|[. ]$') {
            throw '공유 폴더의 서버 또는 공유 이름을 확인하세요.'
        }
        $root = "\\$server\$share"
    } else {
        throw '드라이브 전체 경로 또는 \\서버\공유 경로를 입력하세요.'
    }
    $parts = [Collections.Generic.List[string]]::new()
    foreach ($part in ($rest -split '\\')) {
        if (!$part -or $part -eq '.') { continue }
        if ($part -eq '..') {
            if (!$parts.Count) { throw '루트 위로 이동할 수 없습니다.' }
            $parts.RemoveAt($parts.Count - 1)
            continue
        }
        if ($part -match '[:<>"|?*\x00-\x1f]|[. ]$|^(con|prn|aux|nul|conin\$|conout\$|(?:com|lpt)[0-9¹²³]) *(\.|$)') {
            throw '경로에 사용할 수 없는 이름 또는 문자가 있습니다.'
        }
        $parts.Add($part)
    }
    if (!$parts.Count) { return $root }
    return $root.TrimEnd('\') + '\' + ($parts -join '\')
}

function Get-NKParent {
    param([string]$Path)
    $p = ConvertTo-NKPath $Path
    if ($p -match '^(?:[A-Z]:\\|\\\\[^\\]+\\[^\\]+)$') { return $null }
    return $p.Substring(0, [Math]::Max(3, $p.LastIndexOf('\')))
}

function New-NKTab {
    param([string]$Path)
    [pscustomobject]@{
        Id = [guid]::NewGuid().ToString('N')
        Path = ConvertTo-NKPath $Path
        Back = [Collections.Stack]::new()
        Forward = [Collections.Stack]::new()
    }
}

function New-NKSession {
    param([string]$DefaultPath)
    $panes = foreach ($i in 0..3) {
        $tabs = [Collections.ArrayList]::new()
        [void]$tabs.Add((New-NKTab $DefaultPath))
        [pscustomobject]@{ Tabs = $tabs; Selected = 0 }
    }
    [pscustomobject]@{
        Count = 4; Layout = '4G'; Variants = @{ 1='1'; 2='2COL'; 3='3L'; 4='4G' }; Active = 0; Panes = $panes; Splits = @{}
        NewTab = 'Current'; NewTabPath = ''; Tree = 'Shared'; TreeWidth = 220; PaneTreeWidth = 170; HelpSeen = $false; FindAllAtStart = $false
        ColumnHidden = [string[]]@(); ColumnWidths = @{}
    }
}

function Assert-NKIndex {
    param($Value, $Limit)
    if (($Value -isnot [int] -and $Value -isnot [long]) -or $Value -lt 0 -or $Value -ge $Limit) {
        throw '세션의 패널 또는 탭 번호가 잘못되었습니다.'
    }
}

function Get-NKSessionInt($Data, [string]$Name, [int]$Default, [int]$Min, [int]$Max) {
    $prop = $Data.PSObject.Properties[$Name]
    if (!$prop -or $null -eq $prop.Value -or $prop.Value -is [bool] -or $prop.Value -isnot [ValueType]) { return $Default }
    try { $n = [int][Math]::Round([double]$prop.Value) } catch { return $Default }
    return [Math]::Max($Min, [Math]::Min($Max, $n))
}

function ConvertFrom-NKSessionJson {
    param([string]$Json)
    Set-StrictMode -Version 2
    if (!$Json.TrimStart().StartsWith('{')) { throw '잘못된 세션 형식입니다.' }
    $data = ConvertFrom-Json -InputObject $Json -ErrorAction Stop
    Assert-NKIndex $data.count 5
    Assert-NKIndex $data.active 4
    if ($data.panes -isnot [array] -or $data.panes.Length -ne 4) { throw '패널 정보가 누락되었습니다.' }
    $panes = foreach ($pane in $data.panes) {
        if ($pane.paths -isnot [array]) { throw '탭 정보가 누락되었습니다.' }
        Assert-NKIndex $pane.selected $pane.paths.Length
        $tabs = [Collections.ArrayList]::new()
        foreach ($path in $pane.paths) {
            if ($path -isnot [string]) { throw '탭 경로가 잘못되었습니다.' }
            [void]$tabs.Add((New-NKTab $path))
        }
        [pscustomobject]@{ Tabs = $tabs; Selected = [int]$pane.selected }
    }
    $count = [int]$data.count
    $layout = $script:NKLayoutDefault[$count]
    $layoutProp = $data.PSObject.Properties['layout']
    if ($layoutProp -and $layoutProp.Value -is [string]) {
        $entry = Get-NKLayout $layoutProp.Value
        if ($entry -and $entry.Count -eq $count) { $layout = $entry.Id }
    }
    $variants = @{}
    $variantProp = $data.PSObject.Properties['variants']
    foreach ($n in 1..4) {
        $variants[$n] = $script:NKLayoutDefault[$n]
        if ($variantProp -and $variantProp.Value) {
            $item = $variantProp.Value.PSObject.Properties["$n"]
            if ($item -and $item.Value -is [string]) {
                $entry = Get-NKLayout $item.Value
                if ($entry -and $entry.Count -eq $n) { $variants[$n] = $entry.Id }
            }
        }
    }
    $variants[$count] = $layout
    $active = [int]$data.active
    $orderProp = $data.PSObject.Properties['paneOrder']
    if (!$orderProp -and $script:NKLayoutLegacy.ContainsKey($layout)) {
        # 같은 자리 순서로 옛 칸 번호 → 새 칸 번호를 대응시키고, 남는 칸은 남는 번호에 차례로 둔다.
        $oldLeaves = @(Get-NKLeaves $script:NKLayoutLegacy[$layout])
        $newLeaves = @(Get-NKLeaves (Get-NKLayout $layout).Tree)
        $map = @{}
        for ($k = 0; $k -lt $oldLeaves.Count; $k++) { $map[$oldLeaves[$k]] = $newLeaves[$k] }
        $freeNew = @(0..3 | Where-Object { $newLeaves -notcontains $_ })
        $freeOld = @(0..3 | Where-Object { $oldLeaves -notcontains $_ })
        for ($k = 0; $k -lt $freeOld.Count; $k++) { $map[$freeOld[$k]] = $freeNew[$k] }
        $moved = [object[]]::new(4)
        for ($k = 0; $k -lt 4; $k++) { $moved[$map[$k]] = @($panes)[$k] }
        $panes = $moved
        $active = $map[$active]
    }
    $visible = (Get-NKLayout $layout).Panes
    if ($visible -notcontains $active) { $active = $visible[0] }
    $splits = @{}
    $splitProp = $data.PSObject.Properties['splits']
    if ($splitProp -and $null -ne $splitProp.Value) {
        foreach ($p in $splitProp.Value.PSObject.Properties) {
            $l = Get-NKLayout $p.Name
            if (!$l) { continue }
            $arr = @($p.Value)
            if ($arr.Count -ne $l.Count - 1) { continue }
            $converted = [Collections.Generic.List[double]]::new()
            $ok = $true
            foreach ($x in $arr) {
                try { $d = [double]$x } catch { $ok = $false; break }
                if ($d -lt 0.05 -or $d -gt 0.95) { $ok = $false; break }
                $converted.Add($d)
            }
            if ($ok) { $splits[$l.Id] = [double[]]$converted.ToArray() }
        }
    }
    $newTab = 'Current'
    $prop = $data.PSObject.Properties['newTab']
    if ($prop -and $prop.Value -is [string] -and $prop.Value -in 'Current','Home','Desktop','Documents','Custom') { $newTab = $prop.Value }
    $newTabPath = ''
    $prop = $data.PSObject.Properties['newTabPath']
    if ($prop -and $prop.Value -is [string] -and $prop.Value.Trim()) { try { $newTabPath = ConvertTo-NKPath $prop.Value } catch { $newTabPath = '' } }
    if ($newTab -eq 'Custom' -and !$newTabPath) { $newTab = 'Current' }
    $tree = 'Shared'
    $prop = $data.PSObject.Properties['tree']
    if ($prop -and $prop.Value -is [string] -and $prop.Value -in 'Off','Shared','Pane') { $tree = $prop.Value }
    $treeWidth = Get-NKSessionInt $data 'treeWidth' 220 120 600
    $paneTreeWidth = Get-NKSessionInt $data 'paneTreeWidth' 170 80 400
    $helpSeen = $false; $p = $data.PSObject.Properties['helpSeen']; if ($p -and $p.Value -is [bool]) { $helpSeen = $p.Value }
    $findAllAtStart = $false; $p = $data.PSObject.Properties['findAllAtStart']; if ($p -and $p.Value -is [bool]) { $findAllAtStart = $p.Value }
    $columnKeys = @($script:NKColumns | ForEach-Object { $_.Key })
    $hidden = [Collections.Generic.List[string]]::new()
    $colWidths = @{}
    $prop = $data.PSObject.Properties['columns']
    if ($prop -and $null -ne $prop.Value) {
        $h = $prop.Value.PSObject.Properties['hidden']
        if ($h -and $null -ne $h.Value) {
            foreach ($k in @($h.Value)) {
                if ($k -is [string] -and $k -ne 'Name' -and $columnKeys -contains $k -and !$hidden.Contains($k)) { $hidden.Add($k) }
            }
        }
        $w = $prop.Value.PSObject.Properties['widths']
        if ($w -and $null -ne $w.Value) {
            foreach ($p in $w.Value.PSObject.Properties) {
                if ($columnKeys -notcontains $p.Name) { continue }
                $n = Get-NKSessionInt $w.Value $p.Name -1 30 1000
                if ($n -gt 0) { $colWidths[$p.Name] = $n }
            }
        }
    }
    [pscustomobject]@{ Count = $count; Layout = $layout; Variants = $variants; Active = $active; Panes = $panes; Splits = $splits
        NewTab=$newTab; NewTabPath=$newTabPath; Tree=$tree; TreeWidth=$treeWidth; PaneTreeWidth=$paneTreeWidth; HelpSeen=$helpSeen; FindAllAtStart=$findAllAtStart
        ColumnHidden = [string[]]$hidden.ToArray(); ColumnWidths = $colWidths }
}

function Set-NKSessionLayout($Session,[string]$Id) {
    $l = Get-NKLayout $Id
    if (!$l) { throw '알 수 없는 칸 배치입니다.' }
    $Session.Layout = $l.Id
    $Session.Count = $l.Count
    $Session.Variants[$l.Count] = $l.Id
}

function Get-NKStateFile {
    param([string]$File)
    if ($File -match '^[\\/]{2}') { throw '세션은 로컬에 저장하세요.' }
    $full = [IO.Path]::GetFullPath($File)
    if ($full -match '^[\\/]{2}') { throw '세션은 로컬에 저장하세요.' }
    return $full
}

function Import-NKStateFile {
    param($File)
    $json = [Text.UTF8Encoding]::new($false, $true).GetString([IO.File]::ReadAllBytes($File))
    ConvertFrom-NKSessionJson ($json.TrimStart([char]0xfeff))
}

function Read-NKSession {
    param([string]$File, [string]$DefaultPath)
    $script:NKStateWarning = ''
    try {
        $File = Get-NKStateFile $File
        if ([IO.File]::Exists($File)) { return Import-NKStateFile $File }
        if (![IO.File]::Exists("$File.bak")) { return New-NKSession $DefaultPath }
    } catch { $script:NKStateWarning = '세션 파일을 읽을 수 없습니다.' }
    try {
        $backup = Import-NKStateFile ((Get-NKStateFile $File) + '.bak')
        $script:NKStateWarning = '이전 세션을 백업에서 복원했습니다.'
        return $backup
    } catch {
        $script:NKStateWarning = '세션을 복원할 수 없어 기본 폴더를 열었습니다.'
        return New-NKSession $DefaultPath
    }
}

function ConvertTo-NKSessionJson($Session) {
    $panes = foreach ($pane in $Session.Panes) {
        @{ selected = $pane.Selected; paths = @($pane.Tabs | ForEach-Object { $_.Path }) }
    }
    $variants = @{}
    foreach ($n in 1..4) { $variants["$n"] = [string]$Session.Variants[$n] }
    $splits = @{}
    foreach ($key in $Session.Splits.Keys) { $splits["$key"] = @($Session.Splits[$key]) }
    $colWidths = @{}
    foreach ($key in $Session.ColumnWidths.Keys) { $colWidths["$key"] = [int]$Session.ColumnWidths[$key] }
    ConvertTo-Json -InputObject @{
        count = $Session.Count; active = $Session.Active; panes = @($panes)
        layout = $Session.Layout; variants = $variants; splits = $splits
        newTab = [string]$Session.NewTab; newTabPath = [string]$Session.NewTabPath; tree = [string]$Session.Tree; treeWidth = [int]$Session.TreeWidth; paneTreeWidth = [int]$Session.PaneTreeWidth
        helpSeen = [bool]$Session.HelpSeen
        findAllAtStart = [bool]$Session.FindAllAtStart
        columns = @{ hidden = @($Session.ColumnHidden); widths = $colWidths }
        paneOrder = 2
    } -Depth 6 -ErrorAction Stop
}

function Write-NKSession {
    param([string]$File, $Session)
    $File = Get-NKStateFile $File
    $json = ConvertTo-NKSessionJson $Session
    [void](ConvertFrom-NKSessionJson $json)
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($File))
    $tmp = "$File.$([guid]::NewGuid()).tmp"
    try {
        [IO.File]::WriteAllText($tmp, $json, [Text.UTF8Encoding]::new($false))
        if ([IO.File]::Exists($File)) {
            # 손상된 원본은 정상 백업 위에 덮어쓰지 않는다.
            $backup = "$File.bak"
            try { [void](Import-NKStateFile $File) } catch { $backup = "$tmp.old" }
            [IO.File]::Replace($tmp, $File, $backup)
        } else {
            [IO.File]::Move($tmp, $File)
        }
    } finally {
        [IO.File]::Delete($tmp)
        [IO.File]::Delete("$tmp.old")
    }
}

# Search.ps1
# 독립 실행 공간으로 전달하는 읽기 전용 FindAll vF9 검색기
$script:NKSearchWorker = {
    param([string]$Query, [string]$BaseDir)
    $ErrorActionPreference = 'Stop'
    $rows = [Collections.Generic.List[object]]::new()
    function SearchResult([bool]$success, [string]$summary) {
        [pscustomobject]@{ Ok = $success; Message = $summary; Rows = $rows.ToArray() }
    }
    if ([string]::IsNullOrWhiteSpace($Query)) { return SearchResult $false '검색어를 입력하세요.' }
    $words = $Query.Trim() -split '\s+'
    $utf8 = [Text.UTF8Encoding]::new($false, $true)
    try {
        if ([string]::IsNullOrWhiteSpace($BaseDir)) {
            if (!$env:LOCALAPPDATA) { throw 'LOCALAPPDATA' }
            $BaseDir = [IO.Path]::Combine($env:LOCALAPPDATA, 'findall')
        }
        $settings = [IO.Path]::Combine($BaseDir, 'scopes6.json')
        $index = [IO.Path]::Combine($BaseDir, 'idx6')
        $config = ConvertFrom-Json -InputObject ([IO.File]::ReadAllText($settings, $utf8))
        if ($config.Version -ne 7 -or $config.Scopes -isnot [array]) { throw 'version' }
    } catch {
        return SearchResult $false '아직 FindAll 색인이 없습니다. F4(FindAll 창)를 열면 드라이브 색인을 배경에서 만듭니다.'
    }

    $limit = 1000
    $truncated = $false
    $loaded = $old = 0
    $issues = [Collections.Generic.List[string]]::new()
    $segment = [regex]::new('^[^\\/:*?"<>|\x00-\x1f]+(?<![ .])\z')
    foreach ($scope in $config.Scopes) {
        if ($scope.Index -isnot [bool] -or !$scope.Index) { continue }
        $start = $rows.Count
        $file = $gzip = $reader = $null
        $problem = '범위 설정 오류'
        try {
            $id = [string]$scope.Id
            $root = ([string]$scope.Path).TrimEnd('\')
            if ($id -notmatch '^[a-zA-Z0-9_-]{1,128}\z') { throw 'id' }
            if ($root -notmatch '^(?:[A-Za-z]:|\\\\[^\\]+\\[^\\]+)(?:\\[^\\]+)*\z' -or
                $scope.Path -match '^[A-Za-z]:$') { throw 'root' }
            foreach ($part in ($root -split '\\')) {
                if ($part -and $part -notmatch '^[a-z]:$' -and !$segment.IsMatch($part)) { throw 'component' }
            }
            $metaPath = [IO.Path]::Combine($index, "$id.meta")
            $dataPath = [IO.Path]::Combine($index, "$id.ffx")
            $problem = '색인 누락 또는 접근 불가'
            if (![IO.File]::Exists($metaPath) -or ![IO.File]::Exists($dataPath)) { throw 'missing' }
            $problem = '색인 사용 중 또는 읽기 실패'
            $metaLines = [IO.File]::ReadAllLines($metaPath, $utf8)
            $file = [IO.File]::OpenRead($dataPath)
            $problem = '색인 손상 또는 형식 불일치'
            $meta = @{}
            foreach ($line in $metaLines) {
                $pair = $line.Split([char]'=', 2)
                if ($pair.Length -eq 2) { $meta[$pair[0]] = $pair[1] }
            }
            if ($meta.Root.TrimEnd('\') -ne $root -or $meta.Built -notmatch '^\d+$' -or
                $meta.Items -notmatch '^\d+$') { throw 'metadata' }
            $built = [datetime]::new([long]$meta.Built, [DateTimeKind]::Utc)
            $gzip = [IO.Compression.GZipStream]::new($file, [IO.Compression.CompressionMode]::Decompress)
            $reader = [IO.StreamReader]::new($gzip, $utf8, $true, 65536)
            $header = $reader.ReadLine()
            if ($header -ceq '#FF7') { $fieldCount = 6 }
            elseif ($header -ceq '#FF6') { $fieldCount = 5 }
            else { throw 'header' }
            $dirs = [Collections.Generic.Dictionary[string,string]]::new()
            $parents = [Collections.Generic.Dictionary[string,string]]::new()
            $needed = [Collections.Generic.HashSet[string]]::new()
            $overflow = $false
            $count = 0
            while ($null -ne ($line = $reader.ReadLine())) {
                $fields = $line.Split([char]9)
                if ($fields.Length -ne $fieldCount) { throw 'fields' }
                $isDir = $fields[0] -ceq 'D'
                $name = $fields[-1]
                $cticks = 0L
                if ($isDir) {
                    $key = $fields[1]
                    $parent = $fields[2]
                    $ticks = [long]$fields[3]
                    if ($fieldCount -eq 6) { $cticks = [long]$fields[4] }
                    $size = -1L
                    if ($key -notmatch '^\d+$') { throw 'key' }
                } elseif ($fields[0] -ceq 'F') {
                    $parent = $fields[1]
                    $ticks = [long]$fields[2]
                    $size = [long]$fields[3]
                    if ($fieldCount -eq 6) { $cticks = [long]$fields[4] }
                    if ($size -lt 0) { throw 'size' }
                } else { throw 'type' }
                if ($ticks -lt 0 -or $ticks -gt [datetime]::MaxValue.Ticks) { throw 'date' }
                if ($cticks -lt 0 -or $cticks -gt [datetime]::MaxValue.Ticks) { throw 'date' }
                if ($isDir -and $key -eq '0') {
                    if ($parent -ne '-1' -or $name.TrimEnd('\') -ne $root) { throw 'root' }
                    $dirs.Add('0', $root)
                    continue
                }
                if ($parent -notmatch '^\d+$' -or !$segment.IsMatch($name)) { throw 'path' }
                $count++
                [void]$needed.Add($parent)
                if ($isDir) {
                    $dirs.Add($key, $name)
                    $parents.Add($key, $parent)
                }
                if ($overflow) { continue }
                $hit = $true
                foreach ($word in $words) {
                    if ($name.IndexOf($word, [StringComparison]::OrdinalIgnoreCase) -lt 0) {
                        $hit = $false
                        break
                    }
                }
                if (!$hit) { continue }
                if ($rows.Count -ge $limit) { $overflow = $true; continue }
                $rows.Add([pscustomobject]@{
                    Name = $name
                    FullPath = ''
                    IsDir = $isDir
                    Size = $size
                    Modified = [datetime]::new($ticks, [DateTimeKind]::Local)
                    Created = if ($cticks -gt 0) { [datetime]::new($cticks, [DateTimeKind]::Local) } else { $null }
                    ParentPath = $parent
                })
            }
            if (!$dirs.ContainsKey('0') -or $count -ne [long]$meta.Items) { throw 'count' }
            # 병렬 작성된 색인에서는 부모가 뒤에 나올 수 있다. 순환과 누락을 확인한다.
            $resolved = [Collections.Generic.HashSet[string]]::new()
            [void]$resolved.Add('0')
            $chain = [Collections.Generic.HashSet[string]]::new()
            foreach ($key in $needed) {
                $cursor = $key
                while (!$resolved.Contains($cursor)) {
                    if (!$parents.ContainsKey($cursor) -or !$chain.Add($cursor)) { throw 'parent' }
                    $cursor = $parents[$cursor]
                }
                $resolved.UnionWith($chain)
                $chain.Clear()
            }
            for ($i = $start; $i -lt $rows.Count; $i++) {
                $row = $rows[$i]
                $cursor = $row.ParentPath
                $suffix = ''
                while ($cursor -ne '0') {
                    $suffix = '\' + $dirs[$cursor] + $suffix
                    $cursor = $parents[$cursor]
                }
                $row.ParentPath = $root + $suffix
                $row.FullPath = $row.ParentPath + '\' + $row.Name
                if ($row.ParentPath.Length -eq 2) { $row.ParentPath += '\' }
            }
            $truncated = $overflow
            $loaded++
            if ($built -lt [datetime]::UtcNow.AddDays(-7)) { $old++ }
            if ($truncated) { break }
        } catch {
            $rows.RemoveRange($start, $rows.Count - $start)
            $issues.Add("$($scope.Name) ($problem)")
        } finally {
            if ($reader) { $reader.Dispose() }
            if ($gzip) { $gzip.Dispose() }
            if ($file) { $file.Dispose() }
        }
    }
    $summary = "검색 결과 $($rows.Count)건"
    if (!$loaded) { $summary = '검색 가능한 색인이 없습니다. F4(FindAll 창)를 열어 두면 색인을 만듭니다.' }
    if ($truncated) { $summary += ' · 처음 1,000건만 표시' }
    if ($old) { $summary += " · 7일이 지난 색인 $old개" }
    if ($issues.Count) { $summary += ' · 제외 ' + ($issues -join ', ') }
    SearchResult ($loaded -gt 0) $summary
}

# Local.ps1
$script:NKLocalWorker = {
    param([string]$Root, [string]$Query)

    $ErrorActionPreference = 'Stop'
    $rows = [System.Collections.Generic.List[object]]::new()
    $words = [System.Collections.Generic.List[string]]::new()

    function New-NKLocalResult([bool]$Ok, [string]$Message) {
        [pscustomobject]@{ Ok = $Ok; Rows = $rows.ToArray(); Message = $Message }
    }

    function Get-NKLocalFileError($Cause) {
        while ($null -ne $Cause) {
            if ($Cause -is [System.IO.IOException] -or $Cause -is [System.UnauthorizedAccessException] -or
                $Cause -is [System.Security.SecurityException]) {
                return $Cause
            }
            $Cause = $Cause.InnerException
        }
    }

    if ([string]::IsNullOrWhiteSpace($Query)) {
        return New-NKLocalResult $false '검색어를 입력하세요.'
    }

    $queryText = $Query.Trim()
    $queryPattern = [regex]'\G\s*(?:"([^"]+)"|([^"\s]+))(?=\s|\z)'
    $end = 0
    foreach ($token in $queryPattern.Matches($queryText)) {
        if ($token.Groups[1].Success) {
            $words.Add($token.Groups[1].Value)
        } else {
            $words.Add($token.Groups[2].Value)
        }
        $end = $token.Index + $token.Length
    }
    if ($end -ne $queryText.Length) {
        return New-NKLocalResult $false '검색어의 따옴표를 확인하세요.'
    }

    try {
        $onWindows = [System.Environment]::OSVersion.Platform -eq [System.PlatformID]::Win32NT
        if ([string]::IsNullOrWhiteSpace($Root) -or -not [System.IO.Path]::IsPathRooted($Root) -or
            ($onWindows -and $Root -notmatch '^(?:[A-Za-z]:[\\/]|[\\/]{2}[^\\/]+[\\/][^\\/]+)')) {
            return New-NKLocalResult $false '검색을 시작할 폴더의 전체 경로가 필요합니다.'
        }
        $rootFolder = [System.IO.DirectoryInfo]::new($Root)
    } catch {
        return New-NKLocalResult $false '검색을 시작할 폴더의 경로 형식이 올바르지 않습니다.'
    }

    $limit = 1000
    $queueLimit = 4096
    $budgetSeconds = 20
    $excluded = [System.IO.FileAttributes]::Hidden -bor [System.IO.FileAttributes]::System
    $directoryFlag = [System.IO.FileAttributes]::Directory
    $linkFlag = [System.IO.FileAttributes]::ReparsePoint
    $comparison = [System.StringComparison]::OrdinalIgnoreCase
    $pending = [System.Collections.Generic.Queue[System.IO.DirectoryInfo]]::new()
    $pending.Enqueue($rootFolder)
    $clock = [System.Diagnostics.Stopwatch]::StartNew()
    $skipped = 0
    $queueSkipped = 0
    $truncated = $false
    $timedOut = $false

    while ($pending.Count -gt 0 -and -not $truncated -and -not $timedOut) {
        if ($clock.Elapsed.TotalSeconds -ge $budgetSeconds) {
            $timedOut = $true
            break
        }
        $folder = $pending.Dequeue()
        $isRoot = [object]::ReferenceEquals($folder, $rootFolder)
        $folderPath = $folder.FullName
        $entries = $null
        $entryRead = $false

        try {
            # A queued directory can be replaced with a link before it is visited.
            $attributes = $directoryFlag
            # Windows cannot return file attributes for a bare UNC share.
            if (-not ($isRoot -and $onWindows -and $folderPath -match '^\\\\[^\\]+\\[^\\]+\\?\z')) {
                $attributes = [System.IO.File]::GetAttributes($folderPath)
            }
            if (($attributes -band $linkFlag) -ne 0) {
                if ($isRoot) { return New-NKLocalResult $false '연결 폴더에서 검색을 시작할 수 없습니다.' }
                continue
            }
            if (($attributes -band $directoryFlag) -eq 0) {
                if ($isRoot) { return New-NKLocalResult $false '검색을 시작할 경로가 폴더가 아닙니다.' }
                $skipped++
                continue
            }
            if (-not $isRoot -and ($attributes -band $excluded) -ne 0) { continue }

            $entries = $folder.EnumerateFileSystemInfos().GetEnumerator()
            while ($true) {
                if ($clock.Elapsed.TotalSeconds -ge $budgetSeconds) {
                    $timedOut = $true
                    break
                }
                if (-not $entries.MoveNext()) { break }
                $entryRead = $true
                $entry = $entries.Current

                try {
                    $attributes = $entry.Attributes
                    if (($attributes -band $excluded) -ne 0) { continue }

                    $isDirectory = ($attributes -band $directoryFlag) -ne 0
                    if ($isDirectory -and ($attributes -band $linkFlag) -eq 0) {
                        if ($pending.Count -lt $queueLimit) {
                            $pending.Enqueue($entry)
                        } else {
                            $queueSkipped++
                        }
                    }

                    $name = $entry.Name
                    $matchesQuery = $true
                    foreach ($word in $words) {
                        if ($name.IndexOf($word, $comparison) -lt 0) {
                            $matchesQuery = $false
                            break
                        }
                    }
                    if (-not $matchesQuery) { continue }
                    if ($rows.Count -ge $limit) {
                        $truncated = $true
                        break
                    }

                    $size = [long]-1
                    if (-not $isDirectory) { $size = [long]$entry.Length }
                    $rows.Add([pscustomobject]@{
                        Name       = $name
                        FullPath   = $entry.FullName
                        IsDir      = $isDirectory
                        Size       = $size
                        Modified   = $entry.LastWriteTime
                        Created    = $entry.CreationTime
                        ParentPath = $folderPath
                    })
                } catch {
                    if ($null -eq (Get-NKLocalFileError $_.Exception)) { throw }
                    $skipped++
                }
            }
        } catch {
            $cause = Get-NKLocalFileError $_.Exception
            if ($null -eq $cause) { throw }
            if ($isRoot -and -not $entryRead) {
                if ($cause -is [System.IO.DirectoryNotFoundException] -or $cause -is [System.IO.FileNotFoundException]) {
                    return New-NKLocalResult $false '검색을 시작할 폴더를 찾을 수 없습니다.'
                }
                if ($cause -is [System.UnauthorizedAccessException] -or $cause -is [System.Security.SecurityException]) {
                    return New-NKLocalResult $false '검색을 시작할 폴더에 접근할 권한이 없습니다.'
                }
                return New-NKLocalResult $false '검색을 시작할 폴더를 열 수 없습니다.'
            }
            $skipped++
        } finally {
            if ($null -ne $entries) { $entries.Dispose() }
        }
    }

    $summary = '검색 결과 {0:N0}건' -f $rows.Count
    if ($truncated) { $summary += ' · 처음 1,000건만 표시' }
    if ($timedOut) { $summary += ' · 검색 시간 한도에 도달하여 일부 결과만 표시' }
    if ($queueSkipped -gt 0) { $summary += ' · 대기 한도로 폴더 {0:N0}개 하위 검색 생략' -f $queueSkipped }
    if ($skipped -gt 0) { $summary += ' · 읽을 수 없는 파일 또는 폴더 {0:N0}개 건너뜀' -f $skipped }
    New-NKLocalResult $true $summary
}

# Jobs.ps1
$script:NKFolderWorker = {
    param([string]$Path)

    $ErrorActionPreference = 'Stop'
    $limit = 20000
    $rows = [System.Collections.Generic.List[object]]::new()
    $truncated = $false
    $skipped = 0

    try {
        if ([string]::IsNullOrWhiteSpace($Path) -or -not [System.IO.Path]::IsPathRooted($Path)) {
            throw [System.ArgumentException]::new('An absolute folder path is required.')
        }

        $folder = [System.IO.DirectoryInfo]::new($Path)
        $parentPath = $null
        if ($null -ne $folder.Parent) {
            $parentPath = $folder.Parent.FullName
        }

        $excludedAttributes = [System.IO.FileAttributes]::Hidden -bor [System.IO.FileAttributes]::System
        $entries = $folder.EnumerateFileSystemInfos().GetEnumerator()
        try {
            while ($entries.MoveNext()) {
                $entry = $entries.Current
                try {
                    $attributes = $entry.Attributes
                    if (($attributes -band $excludedAttributes) -ne 0) { continue }
                    if ($rows.Count -ge $limit) {
                        $truncated = $true
                        break
                    }

                    $isDirectory = ($attributes -band [System.IO.FileAttributes]::Directory) -ne 0
                    $size = [long]-1
                    if (-not $isDirectory) {
                        $size = [long]$entry.Length
                    }

                    $rows.Add([pscustomobject]@{
                        Name       = $entry.Name
                        FullPath   = $entry.FullName
                        IsDir      = $isDirectory
                        Size       = $size
                        Modified   = $entry.LastWriteTime
                        Created    = $entry.CreationTime
                        ParentPath = $folder.FullName
                    })
                } catch {
                    $errorCause = $_.Exception.GetBaseException()
                    if ($errorCause -isnot [System.IO.IOException] -and
                        $errorCause -isnot [System.UnauthorizedAccessException]) {
                        throw
                    }
                    $skipped++
                }
            }
        } finally {
            $entries.Dispose()
        }

        $message = '{0:N0}개 항목' -f $rows.Count
        if ($truncated) {
            $message += ' (표시 한도에 도달했습니다.)'
        }
        if ($skipped -gt 0) {
            $message += ' 정보를 읽을 수 없는 {0:N0}개 항목을 건너뛰었습니다.' -f $skipped
        }

        [pscustomobject]@{
            Ok         = $true
            Message    = $message
            Rows       = @($rows | Sort-Object -Property @{ Expression = 'IsDir'; Descending = $true }, 'Name')
            ParentPath = $parentPath
        }
    } catch {
        $errorCause = $_.Exception.GetBaseException()
        $message = if ($errorCause -is [System.UnauthorizedAccessException] -or
            $errorCause -is [System.Security.SecurityException]) {
            '폴더에 대한 접근 권한이 없습니다.'
        } elseif ($errorCause -is [System.IO.DirectoryNotFoundException] -or
            $errorCause -is [System.IO.FileNotFoundException]) {
            '폴더를 찾을 수 없습니다.'
        } elseif ($errorCause -is [System.ArgumentException] -or
            $errorCause -is [System.NotSupportedException] -or
            $errorCause -is [System.IO.PathTooLongException]) {
            '폴더 경로 형식이 올바르지 않거나 경로가 너무 깁니다.'
        } else {
            '폴더를 읽을 수 없습니다. {0}' -f $errorCause.Message
        }

        [pscustomobject]@{
            Ok         = $false
            Message    = $message
            Rows       = @()
            ParentPath = $null
        }
    }
}

$script:NKJobPool = $null
$script:NKJobsByKey = $null
$script:NKJobsActive = $null
$script:NKMaxJobWorkers = 4
$script:NKMaxJobs = 32

function Initialize-NKJobs {
    if ($null -ne $script:NKJobPool) { return }

    $pool = [runspacefactory]::CreateRunspacePool(1, $script:NKMaxJobWorkers)
    $pool.ThreadOptions = [System.Management.Automation.Runspaces.PSThreadOptions]::ReuseThread
    try {
        $pool.Open()
    } catch {
        $pool.Dispose()
        throw
    }

    $script:NKJobsByKey = [ordered]@{}
    $script:NKJobsActive = [System.Collections.Generic.List[object]]::new()
    $script:NKJobPool = $pool
}

function New-NKJobFailure {
    param([string]$Message)

    [pscustomobject]@{
        Ok         = $false
        Message    = $Message
        Rows       = @()
        ParentPath = $null
    }
}

function Invoke-NKPendingJobs {
    foreach ($job in $script:NKJobsByKey.Values) {
        if ($script:NKJobsActive.Count -ge $script:NKMaxJobWorkers) { break }
        if ($null -ne $job.Invocation -or $null -ne $job.Failure) { continue }
        if ($job.Elapsed.Elapsed.TotalSeconds -ge $job.TimeoutSeconds) { continue }

        $invocation = [powershell]::Create()
        try {
            $invocation.RunspacePool = $script:NKJobPool
            $null = $invocation.AddScript($job.Worker.ToString(), $true)
            foreach ($argument in $job.Arguments) {
                $null = $invocation.AddArgument($argument)
            }

            $job.Async = $invocation.BeginInvoke()
            $job.Invocation = $invocation
            $script:NKJobsActive.Add($job)
        } catch {
            $invocation.Dispose()
            $job.Failure = New-NKJobFailure ('작업을 시작할 수 없습니다. {0}' -f $_.Exception.GetBaseException().Message)
        }
    }
}

function Start-NKJob {
    param(
        [Parameter(Mandatory)][string]$Key,
        [Parameter(Mandatory)][scriptblock]$Worker,
        [object[]]$Arguments = @(),
        $Context
    )

    Initialize-NKJobs
    if ($script:NKJobsByKey.Contains($Key)) {
        Stop-NKJob $Key
    } elseif ($script:NKJobsByKey.Count -ge $script:NKMaxJobs) {
        throw [System.InvalidOperationException]::new('대기 중인 작업이 너무 많습니다.')
    }

    $mode = $null
    if ($Context -is [System.Collections.IDictionary]) {
        $mode = $Context['Mode']
    } elseif ($null -ne $Context) {
        $modeProperty = $Context.PSObject.Properties['Mode']
        if ($null -ne $modeProperty) { $mode = $modeProperty.Value }
    }

    $timeoutSeconds = 30
    if ($mode -eq 'Search' -or $Key -match '(?:^|/)search$') {
        $timeoutSeconds = 120
    }

    $script:NKJobsByKey[$Key] = [pscustomobject]@{
        Key            = $Key
        Worker         = $Worker
        Arguments      = $Arguments
        Context        = $Context
        Elapsed        = [System.Diagnostics.Stopwatch]::StartNew()
        TimeoutSeconds = $timeoutSeconds
        Invocation     = $null
        Async          = $null
        StopAsync      = $null
        Failure        = $null
    }
    Invoke-NKPendingJobs
}

function Request-NKJobStop {
    param($Job)

    if ($null -eq $Job.Invocation -or $Job.Async.IsCompleted -or $null -ne $Job.StopAsync) { return }

    try {
        $Job.StopAsync = $Job.Invocation.BeginStop($null, $null)
    } catch {
        # The job can finish between the completion check and the stop request.
    }
}

function Stop-NKJob {
    param([Parameter(Mandatory)][string]$Key)

    if ($null -eq $script:NKJobsByKey -or -not $script:NKJobsByKey.Contains($Key)) { return }

    $job = $script:NKJobsByKey[$Key]
    $script:NKJobsByKey.Remove($Key)
    Request-NKJobStop $job
}

function Receive-NKJobs {
    if ($null -eq $script:NKJobPool) { return }

    $results = [System.Collections.Generic.List[object]]::new()
    foreach ($job in @($script:NKJobsByKey.Values)) {
        if ($null -eq $job.Failure -and $job.Elapsed.Elapsed.TotalSeconds -ge $job.TimeoutSeconds) {
            $job.Failure = New-NKJobFailure '응답 시간이 초과되었습니다.'
        }

        if ($null -ne $job.Failure) {
            Stop-NKJob $job.Key
            $results.Add([pscustomobject]@{ Key = $job.Key; Context = $job.Context; Result = $job.Failure })
        }
    }

    foreach ($job in $script:NKJobsActive.ToArray()) {
        if (-not $job.Async.IsCompleted -or ($null -ne $job.StopAsync -and -not $job.StopAsync.IsCompleted)) {
            continue
        }

        $current = [object]::ReferenceEquals($job, $script:NKJobsByKey[$job.Key])
        $result = $null
        try {
            if ($null -ne $job.StopAsync) {
                $job.Invocation.EndStop($job.StopAsync)
            }
            $output = @($job.Invocation.EndInvoke($job.Async))
            if ($current) {
                if ($job.Invocation.HadErrors) {
                    $jobError = $job.Invocation.Streams.Error[0].Exception.GetBaseException().Message
                    $result = New-NKJobFailure ('작업을 완료하지 못했습니다. {0}' -f $jobError)
                } elseif ($output.Count -eq 1) {
                    $result = $output[0]
                } elseif ($output.Count -gt 1) {
                    $result = $output
                }
            }
        } catch {
            if ($current) {
                $result = New-NKJobFailure ('작업을 완료하지 못했습니다. {0}' -f $_.Exception.GetBaseException().Message)
            }
        } finally {
            $job.Invocation.Dispose()
            $null = $script:NKJobsActive.Remove($job)
        }

        if ($current) {
            $script:NKJobsByKey.Remove($job.Key)
            $results.Add([pscustomobject]@{ Key = $job.Key; Context = $job.Context; Result = $result })
        }
    }

    Invoke-NKPendingJobs
    $results.ToArray()
}

function Close-NKJobs {
    if ($null -eq $script:NKJobPool) { return }

    foreach ($job in $script:NKJobsActive) {
        Request-NKJobStop $job
    }

    # Pool shutdown can wait for a filesystem call. Begin the close without waiting on the UI thread.
    $pool = $script:NKJobPool
    $script:NKJobPool = $null
    $script:NKJobsByKey = $null
    $script:NKJobsActive = $null
    $finishClose = [System.Delegate]::CreateDelegate([System.AsyncCallback], $pool, 'EndClose')
    $null = $pool.BeginClose($finishClose, $null)
}

# Actions.ps1
function Get-NKChildNamePath {
    param([string]$Parent,[string]$Name)
    if (!$Name.Trim() -or $Name.Length -gt 255 -or $Name -match '[\\/]|[. ]\z') {
        throw '경로 구분자, 끝에 점이나 공백이 있는 이름은 사용할 수 없습니다.'
    }
    ConvertTo-NKPath ($Parent.TrimEnd('\') + '\' + $Name)
}

function Assert-NKTransfer {
    param([string]$Source,[string]$Target)
    if ($Target -eq (Get-NKParent $Source)) { throw '다른 대상 폴더를 선택하세요.' }
    if (($Target + '\').StartsWith(($Source + '\'),[StringComparison]::OrdinalIgnoreCase)) {
        throw '자기 자신 또는 하위 폴더로 보낼 수 없습니다.'
    }
}

function Assert-NKRecycle {
    param([string]$Path)
    if ($Path.StartsWith('\\') -or [IO.DriveInfo]::new($Path.Substring(0,3)).DriveType -ne 'Fixed') {
        throw '로컬 고정 드라이브에서만 삭제할 수 있습니다.'
    }
    while ($Path) {
        if ([IO.File]::GetAttributes($Path) -band [IO.FileAttributes]::ReparsePoint) {
            throw '연결된 파일이나 폴더에서는 삭제할 수 없습니다.'
        }
        $Path = Get-NKParent $Path
    }
}

# 이름 비교용 열쇠: 숫자 덩어리를 20자리로 맞춰 Windows 탐색기처럼 2 < 10 이 되게 한다.
# (앞의 0은 무시되어 01과 1은 같은 순서로 본다. 21자리 이상 숫자는 뒤 20자리만 비교한다.)
function Get-NKNatKeys {
    param([string[]]$Names)
    [string[]]@($Names -replace '(\d+)', '00000000000000000000$1' -replace '(?<!\d)\d*?(\d{20})(?!\d)', '$1')
}

# 행들을 이름의 숫자 크기 순으로 정렬해 배열로 돌려준다.
function Sort-NKByName {
    param([object[]]$Items, [switch]$Descending)
    if (!$Items -or $Items.Length -lt 2) { return ,[object[]]@($Items) }
    $keys = Get-NKNatKeys ([string[]]@(foreach ($r in $Items) { [string]$r.Name }))
    $arr = [object[]]$Items.Clone()
    [Array]::Sort([Array]$keys, [Array]$arr, [Collections.IComparer][StringComparer]::CurrentCultureIgnoreCase)
    if ($Descending) { [Array]::Reverse($arr) }
    return ,$arr
}

function Test-NKDocument {
    param([string]$Path)
    $Path -match '\.(pdf|txt|csv|docx|xlsx|pptx|hwp|hwpx|png|jpg|jpeg|gif|bmp|tif|tiff)\z'
}

function Invoke-NKAction {
    param([string]$Action,[string[]]$Paths,[string]$Destination)
    $ErrorActionPreference = 'Stop'
    $changed = $false
    try {
        if ($Action -eq 'Paste') {
            $data = [Windows.Forms.Clipboard]::GetDataObject()
            if (!$data -or !$data.GetDataPresent('FileDrop',$false)) { throw '먼저 파일이나 폴더를 복사하세요.' }
            $Paths = $data.GetData('FileDrop',$false)
            $effect = $data.GetData('Preferred DropEffect',$false)
            $Action = 'CopyTo'
            if ($effect -is [IO.MemoryStream] -and $effect.Length -eq 4 -and
                [BitConverter]::ToInt32($effect.ToArray(),0) -eq 2) { $Action = 'MoveTo' }
        }
        if ($Action -in 'CopyTo','MoveTo','NewFolder','Explorer') {
            $Destination = ConvertTo-NKPath $Destination
            if (![IO.Directory]::Exists($Destination)) { throw '대상 폴더를 열 수 없습니다.' }
            if ($Action -eq 'Explorer') {
                $shell = New-Object -ComObject Shell.Application
                $shell.Explore($Destination)
                return
            }
            if ($Action -eq 'NewFolder') {
                $target = New-NKFolderName $Destination
                [void][IO.Directory]::CreateDirectory($target)
                $script:NKRenameAfter = [pscustomobject]@{ Path = $target; Until = [datetime]::UtcNow.AddSeconds(10) }
                $changed = $true
                return
            }
        }
        if (!$Paths -or !$Paths.Count) { throw '파일이나 폴더를 선택하세요.' }
        if ($Action -in 'Rename','Open','Properties' -and $Paths.Count -ne 1) {
            throw '항목 하나만 선택하세요.'
        }
        $items = [Collections.Specialized.StringCollection]::new()
        $seen = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
        foreach ($raw in $Paths) {
            $p = ConvertTo-NKPath $raw
            if ($p -ne $raw -or ($Action -ne 'CopyPath' -and !(Get-NKParent $p))) {
                throw "루트 또는 잘못된 경로입니다. $raw"
            }
            if (!$seen.Add($p)) { continue }
            if ($Action -in 'CopyTo','MoveTo') { Assert-NKTransfer $p $Destination }
            if ($Action -eq 'Delete') { Assert-NKRecycle $p }
            if ($Action -notin 'CopyPath','Copy','Cut') {
                $attr = [IO.File]::GetAttributes($p)
                if ($Action -eq 'Open' -and ($attr -band ([IO.FileAttributes]::Directory -bor [IO.FileAttributes]::ReparsePoint) -or !(Test-NKDocument $p))) {
                    throw '일반 문서와 이미지만 열 수 있습니다.'
                }
            }
            [void]$items.Add($p)
        }
        $first = $items[0]
        $parent = Get-NKParent $first
        $leaf = [IO.Path]::GetFileName($first)
        if ($Action -in 'Delete','MoveTo') {
            foreach ($item in $items) {
                $ancestor = Get-NKParent $item
                while ($ancestor) {
                    if ($seen.Contains($ancestor)) { throw '상위 폴더와 그 안의 항목을 함께 선택할 수 없습니다.' }
                    $ancestor = Get-NKParent $ancestor
                }
            }
            $question = if ($Action -eq 'Delete') {
                '휴지통으로 보내시겠습니까? 설정이나 용량에 따라 영구 삭제될 수 있습니다.'
            } else { "다음 폴더로 이동하시겠습니까? $Destination" }
            $preview = ($items | Select-Object -First 5) -join [Environment]::NewLine
            if ($items.Count -gt 5) { $preview += ' …' }
            if ([Windows.Forms.MessageBox]::Show($script:NKForm,
                "$question

선택 항목 $($items.Count)개
$preview",'네칸','YesNo','Warning','Button2') -ne 'Yes') { return }
        }
        switch ($Action) {
            { $_ -in 'Copy','Cut' } {
                $data = [Windows.Forms.DataObject]::new()
                $data.SetFileDropList($items)
                $mode = if ($Action -eq 'Cut') { 2 } else { 5 }
                $stream = [IO.MemoryStream]::new([BitConverter]::GetBytes([int]$mode))
                $data.SetData('Preferred DropEffect',$false,$stream)
                [Windows.Forms.Clipboard]::SetDataObject($data,$true)
                $label = if ($mode -eq 2) { '잘라내기' } else { '복사' }
                Set-NKNotice "$label · $($items.Count)개 선택됨"
            }
            'CopyPath' { [Windows.Forms.Clipboard]::SetText(($items -join [Environment]::NewLine)) }
            { $_ -in 'CopyTo','MoveTo' } {
                $shell = New-Object -ComObject Shell.Application
                $folder = $shell.NameSpace($Destination)
                if (!$folder) { throw 'Windows에서 대상 폴더를 열 수 없습니다.' }
                $changed = $true
                foreach ($item in $items) {
                    if ($Action -eq 'MoveTo') { $folder.MoveHere([string]$item,0) }
                    else { $folder.CopyHere([string]$item,0) }
                }
                Set-NKNotice 'Windows에 작업을 요청했습니다. 완료 후 F5로 확인하세요.'
            }
            'Delete' {
                $changed = $true
                foreach ($item in $items) {
                    Assert-NKRecycle $item
                    if ([IO.Directory]::Exists($item)) {
                        [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteDirectory($item,'AllDialogs','SendToRecycleBin','ThrowException')
                    } else {
                        [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteFile($item,'AllDialogs','SendToRecycleBin','ThrowException')
                    }
                }
            }
            'Rename' {
                $name = [Microsoft.VisualBasic.Interaction]::InputBox('새 이름','이름 바꾸기',$leaf)
                if (!$name -or $name -ceq $leaf) { return }
                $target = Get-NKChildNamePath $parent $name
                if ([IO.Directory]::Exists($first)) { [IO.Directory]::Move($first,$target) }
                else { [IO.File]::Move($first,$target) }
                $changed = $true
            }
            'Open' {
                $info = [Diagnostics.ProcessStartInfo]::new($first)
                $info.UseShellExecute = $true
                $info.Verb = 'open'
                [void][Diagnostics.Process]::Start($info)
            }
            'Properties' {
                $shell = New-Object -ComObject Shell.Application
                $shell.NameSpace($parent).ParseName($leaf).InvokeVerb('properties')
            }
            default { throw '지원하지 않는 작업입니다.' }
        }
    } catch [OperationCanceledException] {
        Set-NKNotice '작업을 취소했습니다.'
    } catch {
        [void][Windows.Forms.MessageBox]::Show($script:NKForm,$_.Exception.Message,'네칸 · 작업 오류','OK','Warning')
    } finally {
        if ($changed) { Request-NKRefresh }
    }
}

$script:NKLabelEditing = $false
$script:NKRenameArmed = $false
$script:NKRenameAfter = $null

function Start-NKRename([int]$Index) {
    $v = $script:NKViews[$Index]
    if ($script:NKPending.ContainsKey($Index)) { throw '조회 완료 후 다시 시도하세요.' }
    if ($script:NKResults.ContainsKey($Index)) { throw '먼저 대상 폴더를 여세요.' }
    if ($v.List.SelectedItems.Count -ne 1) { throw '항목 하나만 선택하세요.' }
    $item = $v.List.SelectedItems[0]
    $item.EnsureVisible()
    [void]$v.List.Focus()
    # 목록의 LabelEdit 는 항상 켜 두고, 이 함수로 시작한 편집만 허용한다(느린 두 번 클릭으로 잘못 열리는 것 방지).
    $script:NKRenameArmed = $true
    try { $item.BeginEdit() } finally { $script:NKRenameArmed = $false }
    $name = [string]$item.Tag.Name
    $stem = $name.Length
    if (!$item.Tag.IsDir) {
        $dot = $name.LastIndexOf('.')
        if ($dot -gt 0) { $stem = $dot }
    }
    if ($stem -lt $name.Length -and (Initialize-NKListEdit)) { [void][NeKan.ListEdit]::SelectStem($v.List.Handle, $stem) }
}

# 성공하면 새 전체 경로, 바꿀 것이 없으면 $null. 실패하면 예외.
function Rename-NKItem([string]$Path, [string]$Name) {
    $Path = ConvertTo-NKPath $Path
    $parent = Get-NKParent $Path
    if (!$parent) { throw '루트는 이름을 바꿀 수 없습니다.' }
    if ($null -eq $Name) { return $null }
    $Name = $Name.Trim()
    $leaf = [IO.Path]::GetFileName($Path)
    if (!$Name -or $Name -ceq $leaf) { return $null }
    $target = Get-NKChildNamePath $parent $Name
    $caseOnly = $target.Equals($Path, [StringComparison]::OrdinalIgnoreCase)
    if (!$caseOnly -and ([IO.Directory]::Exists($target) -or [IO.File]::Exists($target))) { throw '같은 이름의 항목이 있습니다.' }
    $isDir = [IO.Directory]::Exists($Path)
    if ($caseOnly) {
        # 대소문자만 바꿀 때는 임시 이름을 거친다.
        $temp = Get-NKChildNamePath $parent ('~nk' + [guid]::NewGuid().ToString('N').Substring(0,8))
        if ($isDir) { [IO.Directory]::Move($Path, $temp) } else { [IO.File]::Move($Path, $temp) }
        try {
            if ($isDir) { [IO.Directory]::Move($temp, $target) } else { [IO.File]::Move($temp, $target) }
        } catch {
            # 두 번째 단계가 실패하면 원래 이름으로 되돌린다.
            if ($isDir) { [IO.Directory]::Move($temp, $Path) } else { [IO.File]::Move($temp, $Path) }
            throw
        }
    } elseif ($isDir) { [IO.Directory]::Move($Path, $target) }
    else { [IO.File]::Move($Path, $target) }
    return $target
}

function New-NKFolderName([string]$Destination) {
    for ($n = 1; $n -le 99; $n++) {
        $name = if ($n -eq 1) { '새 폴더' } else { "새 폴더 ($n)" }
        $target = Get-NKChildNamePath $Destination $name
        if (![IO.Directory]::Exists($target) -and ![IO.File]::Exists($target)) { return $target }
    }
    throw '새 폴더 이름을 정할 수 없습니다. 기존 "새 폴더"를 정리하세요.'
}

# View.ps1
function New-NKControl($Type,$Dock,$Width,$Height,$Caption='') {
    $c = New-Object "System.Windows.Forms.$Type"
    $c.Dock = $Dock
    $c.Size = [Drawing.Size]::new($Width,$Height)
    if ($Caption) { $c.Text = $Caption }
    if ($Type -eq 'Button') {
        $c.FlatStyle = 'Flat'
        $c.FlatAppearance.BorderSize = 0
        $c.BackColor = 'White'
        $c.ForeColor = $script:NKNavy
        $c.Margin = [Windows.Forms.Padding]::new(1)
    }
    if ($Type -eq 'Label') {
        $c.TextAlign = 'MiddleCenter'
        $c.UseMnemonic = $false
        $c.AutoEllipsis = $true
    }
    return $c
}

# Layout.ps1
function Get-NKLeaves($Node) {
    if ($Node -is [int]) { return [int[]]@($Node) }
    return [int[]](@(Get-NKLeaves $Node.A) + @(Get-NKLeaves $Node.B))
}

$script:NKLayouts = [ordered]@{}
foreach ($def in @(
    ,@('1',    1, '1칸',               0)
    ,@('2COL', 2, '좌우 2칸',          @{O='Vertical';A=0;B=1})
    ,@('2ROW', 2, '위아래 2칸',        @{O='Horizontal';A=0;B=2})
    ,@('3L',   3, '왼쪽 1 + 오른쪽 2', @{O='Vertical';A=0;B=@{O='Horizontal';A=1;B=3}})
    ,@('3R',   3, '왼쪽 2 + 오른쪽 1', @{O='Vertical';A=@{O='Horizontal';A=0;B=2};B=1})
    ,@('3T',   3, '위 1 + 아래 2',     @{O='Horizontal';A=0;B=@{O='Vertical';A=2;B=3}})
    ,@('3B',   3, '위 2 + 아래 1',     @{O='Horizontal';A=@{O='Vertical';A=0;B=1};B=2})
    ,@('3COL', 3, '세로 3열',          @{O='Vertical';A=0;B=@{O='Vertical';A=1;B=2}})
    ,@('3ROW', 3, '가로 3행',          @{O='Horizontal';A=0;B=@{O='Horizontal';A=1;B=2}})
    ,@('4G',   4, '2×2 격자',          @{O='Vertical';A=@{O='Horizontal';A=0;B=2};B=@{O='Horizontal';A=1;B=3}})
    ,@('4L',   4, '왼쪽 1 + 오른쪽 3', @{O='Vertical';A=0;B=@{O='Horizontal';A=1;B=@{O='Horizontal';A=2;B=3}}})
    ,@('4R',   4, '왼쪽 3 + 오른쪽 1', @{O='Vertical';A=@{O='Horizontal';A=0;B=@{O='Horizontal';A=2;B=3}};B=1})
    ,@('4T',   4, '위 1 + 아래 3',     @{O='Horizontal';A=0;B=@{O='Vertical';A=1;B=@{O='Vertical';A=2;B=3}}})
    ,@('4B',   4, '위 3 + 아래 1',     @{O='Horizontal';A=@{O='Vertical';A=0;B=@{O='Vertical';A=1;B=2}};B=3})
    ,@('4COL', 4, '세로 4열',          @{O='Vertical';A=0;B=@{O='Vertical';A=1;B=@{O='Vertical';A=2;B=3}}})
    ,@('4ROW', 4, '가로 4행',          @{O='Horizontal';A=0;B=@{O='Horizontal';A=1;B=@{O='Horizontal';A=2;B=3}}})
)) {
    $script:NKLayouts[$def[0]] = [pscustomobject]@{ Id=$def[0]; Count=$def[1]; Name=$def[2]; Tree=$def[3]; Panes=[int[]]@(@(Get-NKLeaves $def[3]) | Sort-Object) }
}
# v2.0 의 1~4칸과 같은 배치. 세션에 배치 정보가 없을 때와 칸 수 버튼의 기본값으로 쓴다.
$script:NKLayoutDefault = @{ 1='1'; 2='2COL'; 3='3L'; 4='4G' }
# 2.4 이하에서 저장한 세션은 같은 자리에 같은 칸이 보이도록 칸 내용을 옮긴다.
$script:NKLayoutLegacy = @{
    '2ROW' = @{O='Horizontal';A=0;B=1}
    '3L'   = @{O='Vertical';A=0;B=@{O='Horizontal';A=1;B=2}}
    '3T'   = @{O='Horizontal';A=0;B=@{O='Vertical';A=1;B=2}}
}

function Get-NKSpan($Node,[string]$O) {
    if ($Node -is [int]) { return 1 }
    $a = Get-NKSpan $Node.A $O; $b = Get-NKSpan $Node.B $O
    if ($Node.O -eq $O) { return $a + $b }
    return [Math]::Max($a,$b)
}

function Get-NKRatio($Node) {
    $a = Get-NKSpan $Node.A $Node.O; $b = Get-NKSpan $Node.B $Node.O
    return $a / ($a + $b)
}

function Get-NKLayoutRects($Node,[Drawing.RectangleF]$Rect) {
    if ($Node -is [int]) { return [pscustomobject]@{ Index = $Node; Rect = $Rect } }
    $r = Get-NKRatio $Node
    if ($Node.O -eq 'Vertical') {
        $w = $Rect.Width * $r
        $ra = [Drawing.RectangleF]::new($Rect.X, $Rect.Y, $w, $Rect.Height)
        $rb = [Drawing.RectangleF]::new($Rect.X + $w, $Rect.Y, $Rect.Width - $w, $Rect.Height)
    } else {
        $h = $Rect.Height * $r
        $ra = [Drawing.RectangleF]::new($Rect.X, $Rect.Y, $Rect.Width, $h)
        $rb = [Drawing.RectangleF]::new($Rect.X, $Rect.Y + $h, $Rect.Width, $Rect.Height - $h)
    }
    Get-NKLayoutRects $Node.A $ra
    Get-NKLayoutRects $Node.B $rb
}

function Get-NKLayout([string]$Id) {
    if ($Id -and $script:NKLayouts.Contains($Id)) { return $script:NKLayouts[$Id] }
    return $null
}

function Get-NKVisiblePanes {
    $l = Get-NKLayout $script:NKSession.Layout
    if (!$l) { $l = Get-NKLayout $script:NKLayoutDefault[$script:NKSession.Count] }
    return [int[]]$l.Panes
}

function Test-NKPaneVisible([int]$Index) { return (Get-NKVisiblePanes) -contains $Index }

# 이전 배치에서 칸 $Index 가 있던 자리(중심점)를 새 배치에서 차지하는 칸
function Get-NKPaneAtSamePlace([string]$OldLayout, [string]$NewLayout, [int]$Index) {
    $old = Get-NKLayout $OldLayout
    $new = Get-NKLayout $NewLayout
    if (!$new) { return 0 }
    if ($new.Panes -contains $Index) { return $Index }
    if ($old) {
        $unit = [Drawing.RectangleF]::new(0, 0, 1, 1)
        $from = @(Get-NKLayoutRects $old.Tree $unit) | Where-Object { $_.Index -eq $Index } | Select-Object -First 1
        if ($from) {
            $cx = $from.Rect.X + $from.Rect.Width / 2
            $cy = $from.Rect.Y + $from.Rect.Height / 2
            foreach ($leaf in @(Get-NKLayoutRects $new.Tree $unit)) {
                $r = $leaf.Rect
                if ($cx -ge $r.X -and $cx -lt $r.Right -and $cy -ge $r.Y -and $cy -lt $r.Bottom) { return $leaf.Index }
            }
        }
    }
    return $new.Panes[0]
}

function New-NKLayoutImages {
    $list = [Windows.Forms.ImageList]::new()
    $list.ImageSize = [Drawing.Size]::new(16,16)
    $list.ColorDepth = 'Depth32Bit'
    foreach ($l in $script:NKLayouts.Values) {
        $bmp = [Drawing.Bitmap]::new(16,16)
        $g = [Drawing.Graphics]::FromImage($bmp)
        $brush = [Drawing.SolidBrush]::new([Drawing.Color]::FromArgb(198,212,224))
        try {
            $g.FillRectangle([Drawing.Brushes]::White,1,2,14,12)
            foreach ($leaf in @(Get-NKLayoutRects $l.Tree ([Drawing.RectangleF]::new(1,2,14,12)))) {
                $x = [int][Math]::Round($leaf.Rect.X); $y = [int][Math]::Round($leaf.Rect.Y)
                $w = [int][Math]::Round($leaf.Rect.Right) - $x; $h = [int][Math]::Round($leaf.Rect.Bottom) - $y
                $g.FillRectangle($brush,$x,$y,$w,$h)
                $g.DrawRectangle([Drawing.Pens]::SteelBlue,$x,$y,$w-1,$h-1)
            }
        } finally { $brush.Dispose(); $g.Dispose() }
        [void]$list.Images.Add($l.Id, $bmp)
    }
    return $list
}

$script:NKColumns = @(
    [pscustomobject]@{ Key='Name';       Text='이름';      Width=240; Align='Left'  }
    [pscustomobject]@{ Key='Type';       Text='형식';      Width=120; Align='Left'  }
    [pscustomobject]@{ Key='Size';       Text='크기';      Width=80;  Align='Right' }
    [pscustomobject]@{ Key='Modified';   Text='수정 날짜'; Width=125; Align='Left'  }
    [pscustomobject]@{ Key='Created';    Text='만든 날짜'; Width=125; Align='Left'  }
    [pscustomobject]@{ Key='ParentPath'; Text='상위 폴더'; Width=280; Align='Left'  }
)

function New-NKPaneView($Index) {
    $root = New-NKControl Panel Fill 480 320
    $root.Padding = [Windows.Forms.Padding]::new(2)
    $head = New-NKControl Panel Top 480 30
    $head.BackColor = $script:NKLight
    $num = New-NKControl Label Left 30 30 "$($Index+1)"
    $tabs = New-NKControl TabControl Fill 390 30
    $tabs.ShowToolTips = $true
    $add = New-NKControl Button Right 31 30 '+'
    $script:NKTips.SetToolTip($add,"새 탭  Ctrl+T`n탭 줄 빈 곳 클릭도 새 탭 · 오른쪽 클릭: 새 탭에 보여줄 폴더 선택")
    $close = New-NKControl Button Right 31 30 '×'
    $head.Controls.AddRange(@($tabs,$num,$add,$close))

    $bar = New-NKControl Panel Top 480 34
    $bar.Padding = [Windows.Forms.Padding]::new(3,5,3,4)
    $bar.BackColor = 'White'
    $back = New-NKControl Button Left 26 25 '←'
    $forward = New-NKControl Button Left 26 25 '→'
    $up = New-NKControl Button Left 26 25 '↑'
    $refresh = New-NKControl Button Right 28 25 '↻'
    $address = New-NKControl TextBox Fill 250 25
    $filter = New-NKControl TextBox Right 72 25
    $script:NKTips.SetToolTip($filter,'F3  현재 목록에서 입력한 단어가 모두 들어간 이름만 표시합니다.')
    $paneTools = [ordered]@{
        NewFolder = @([char]0xE8F4, '새폴더', '새 폴더  Ctrl+Shift+N')
        Paste     = @([char]0xE77F, '붙여', '붙여넣기  Ctrl+V')
        Rename    = @([char]0xE8AC, '이름', '이름 바꾸기  F2')
        Delete    = @([char]0xE74D, '삭제', '삭제  Delete')
        More      = @([char]0xE712, '…', '더 보기 (복사 · 잘라내기 · 경로 복사 · 속성 등)')
    }
    $toolButtons = [Collections.Generic.List[object]]::new()
    foreach ($key in $paneTools.Keys) {
        $spec = $paneTools[$key]
        if ($script:NKGlyphFont) {
            $tb = New-NKControl Button Right 26 25 ([string]$spec[0])
            $tb.Font = $script:NKGlyphFont
        } else {
            $tb = New-NKControl Button Right 42 25 $spec[1]
        }
        $tb.Tag = $key
        $script:NKTips.SetToolTip($tb, $spec[2])
        $toolButtons.Add($tb)
    }
    $bar.Controls.AddRange(@(@($address,$refresh,$filter) + $toolButtons.ToArray() + @($up,$forward,$back)))
    $status = New-NKControl Label Bottom 480 24
    $status.TextAlign = 'MiddleLeft'
    $status.BackColor = $script:NKLight
    $list = New-NKControl ListView Fill 480 230
    $list.View = 'Details'
    $list.BorderStyle = 'None'
    $list.FullRowSelect = $true
    $list.MultiSelect = $true
    $list.HideSelection = $false
    $list.LabelEdit = $true
    $list.ShowItemToolTips = $true
    $list.SmallImageList = $script:NKIcons
    $list.LargeImageList = $script:NKIcons
    foreach ($c in $script:NKColumns) { [void]$list.Columns.Add($c.Text,$c.Width,[Windows.Forms.HorizontalAlignment]$c.Align) }
    $treeInfo = New-NKTree $Index
    $treeInfo.Tree.Dock = 'Left'
    $treeInfo.Tree.Width = 170
    $treeSplit = [Windows.Forms.Splitter]::new()
    $treeSplit.Dock = 'Left'
    $treeSplit.Width = 4
    $treeSplit.MinSize = 80
    $treeSplit.MinExtra = 150
    $treeSplit.BackColor = $script:NKLight
    $treeSplit.Tag = $Index
    $treeSplit.add_SplitterMoved({
        try {
            $w = [Math]::Max(80, [Math]::Min(400, $script:NKViews[$this.Tag].TreeInfo.Tree.Width))
            $script:NKSession.PaneTreeWidth = $w
            foreach ($other in $script:NKViews) { if ($other.TreeInfo.Tree.Width -ne $w) { $other.TreeInfo.Tree.Width = $w } }
            Set-NKDirty
        } catch { Set-NKNotice $_.Exception.Message }
    })
    $root.Controls.AddRange(@($list,$treeSplit,$treeInfo.Tree,$status,$bar,$head))
    $timer = [Windows.Forms.Timer]::new()
    $timer.Interval = 220
    $timer.Tag = $Index
    $timer.add_Tick({
        $this.Stop()
        $view = $script:NKViews[$this.Tag]
        if (!$view.Root.IsDisposed) { Show-NKRows $view.Index $view.Rows $view.Message }
    })
    $v = [pscustomobject]@{
        FilterTimer=$timer; AddressTabId=$null; AddressPath=$null
        Index=$Index; Root=$root; Number=$num; Tabs=$tabs; Address=$address
        Back=$back; Forward=$forward; Up=$up; Refresh=$refresh; Filter=$filter
        AddTab=$add; CloseTab=$close; List=$list; Status=$status; Rows=@()
        Message=''; SortColumn=0; Descending=$false
        TreeInfo=$treeInfo; TreeSplitter=$treeSplit
        PaneTools=$toolButtons.ToArray()
    }
    $list.Tag = $filter.Tag = $Index
    $list.add_ColumnClick({
        param($sender,$eventArgs)
        $view = $script:NKViews[$sender.Tag]
        $view.Descending = ($view.SortColumn -eq $eventArgs.Column -and !$view.Descending)
        $view.SortColumn = $eventArgs.Column
        Show-NKRows $view.Index $view.Rows $view.Message
    })
    $list.add_ColumnWidthChanging({
        param($sender,$e)
        if ($script:NKColumnSync) { return }
        try {
            if ($script:NKSession.ColumnHidden -contains $script:NKColumns[$e.ColumnIndex].Key) { $e.Cancel = $true; $e.NewWidth = 0 }
        } catch { }
    })
    $list.add_ColumnWidthChanged({
        param($sender,$e)
        if ($script:NKColumnSync) { return }
        try {
            $key = $script:NKColumns[$e.ColumnIndex].Key
            if ($script:NKSession.ColumnHidden -contains $key) { return }
            $w = $sender.Columns[$e.ColumnIndex].Width
            if ($w -lt 30) { return }
            $script:NKSession.ColumnWidths[$key] = [int][Math]::Min(1000, $w)
            Set-NKDirty
            Update-NKColumns
        } catch { Set-NKNotice $_.Exception.Message }
    })
    $filter.add_TextChanged({
        if (!$script:NKRendering) {
            $view = $script:NKViews[$this.Tag]
            $view.FilterTimer.Stop()
            if ($null -ne $view.Rows -and $view.Rows.Count -gt 1500) {
                $view.List.Items.Clear()
                $view.Status.Text = '  필터 적용 중…'
                $view.FilterTimer.Start()
            } else {
                Show-NKRows $view.Index $view.Rows $view.Message
            }
        }
    })
    return $v
}

function Set-NKSearchMode {
    param([ValidateSet('Local','Search')][string]$Mode='Search')
    $script:NKSearchMode = $Mode
    $localMode = $Mode -eq 'Local'
    $script:NKLocalFind.BackColor = if ($localMode) { $script:NKAccent } else { $script:NKLight }
    $script:NKLocalFind.ForeColor = if ($localMode) { 'White' } else { $script:NKNavy }
    $script:NKFind.BackColor = if ($localMode) { $script:NKLight } else { $script:NKAccent }
    $script:NKFind.ForeColor = if ($localMode) { $script:NKNavy } else { 'White' }
    $scope = if ($localMode) { '현재 폴더와 하위 폴더' } else { 'FindAll 색인' }
    $script:NKTips.SetToolTip($script:NKQuery,"Enter  $scope 검색")
}

# Icons.ps1
# 확장자별 Windows 기본 아이콘과 형식 이름. SHGFI_USEFILEATTRIBUTES 로 파일·네트워크를 읽지 않는다.
function Initialize-NKShellInfo {
    if ($null -ne $script:NKShellInfo) { return }
    $script:NKShellInfo = $false
    try {
        if (!('NeKan.ShellInfo' -as [type])) {
            Add-Type -ReferencedAssemblies System.Drawing -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
namespace NeKan {
    public static class ShellInfo {
        [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
        struct SHFILEINFO {
            public IntPtr hIcon;
            public int iIcon;
            public uint dwAttributes;
            [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 260)] public string szDisplayName;
            [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 80)] public string szTypeName;
        }
        [DllImport("shell32.dll", CharSet = CharSet.Unicode)]
        static extern IntPtr SHGetFileInfo(string pszPath, uint dwFileAttributes, ref SHFILEINFO psfi, uint cbFileInfo, uint uFlags);
        [DllImport("user32.dll")]
        static extern bool DestroyIcon(IntPtr hIcon);
        public static System.Drawing.Bitmap Get(string extension, bool folder, out string typeName) {
            typeName = "";
            try {
                string path = folder ? "folder" : ("file" + (extension ?? ""));
                uint attr = folder ? 0x10u : 0x80u;
                uint flags = 0x100u | 0x1u | 0x400u | 0x10u;
                SHFILEINFO info = new SHFILEINFO();
                SHGetFileInfo(path, attr, ref info, (uint)Marshal.SizeOf(typeof(SHFILEINFO)), flags);
                typeName = (info.szTypeName ?? "").Trim();
                if (info.hIcon == IntPtr.Zero) return null;
                try {
                    using (var icon = System.Drawing.Icon.FromHandle(info.hIcon)) { return icon.ToBitmap(); }
                } finally { DestroyIcon(info.hIcon); }
            } catch (Exception) { typeName = ""; return null; }
        }
    }
}
'@
        }
        $script:NKShellInfo = $true
    } catch { $script:NKShellInfo = $false }
}

# 이름 편집 상자에서 확장자 앞까지만 선택한다. Add-Type 이 막히면 전체 선택(기본 동작)으로 둔다.
function Initialize-NKListEdit {
    if ($null -ne $script:NKListEdit) { return $script:NKListEdit }
    $script:NKListEdit = $false
    try {
        if (!('NeKan.ListEdit' -as [type])) {
            Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
namespace NeKan {
    public static class ListEdit {
        [DllImport("user32.dll")]
        static extern IntPtr SendMessage(IntPtr hWnd, int msg, IntPtr wParam, IntPtr lParam);
        public static bool SelectStem(IntPtr list, int length) {
            IntPtr edit = SendMessage(list, 0x1018, IntPtr.Zero, IntPtr.Zero);
            if (edit == IntPtr.Zero) return false;
            SendMessage(edit, 0xB1, IntPtr.Zero, new IntPtr(length));
            return true;
        }
        [StructLayout(LayoutKind.Sequential)]
        struct RECT { public int Left, Top, Right, Bottom; }
        [DllImport("user32.dll")]
        static extern bool GetWindowRect(IntPtr hWnd, out RECT rect);
        public static int HeaderHeight(IntPtr list) {
            IntPtr header = SendMessage(list, 0x101F, IntPtr.Zero, IntPtr.Zero);
            if (header == IntPtr.Zero) return 0;
            RECT r;
            if (!GetWindowRect(header, out r)) return 0;
            return r.Bottom - r.Top;
        }
    }
}
'@
        }
        $script:NKListEdit = $true
    } catch { $script:NKListEdit = $false }
    return $script:NKListEdit
}

function Get-NKKind($Name,[bool]$IsDir) {
    if ($IsDir) { $ext = '<dir>' } else {
        try { $ext = [IO.Path]::GetExtension($Name).ToLowerInvariant() } catch { $ext = '' }
    }
    if ($null -eq $ext) { $ext = '' }
    if ($script:NKKinds.ContainsKey($ext)) { return $script:NKKinds[$ext] }
    $fallback = if ($IsDir) { '파일 폴더' } elseif ($ext -eq '') { '파일' } else { '{0} 파일' -f $ext.TrimStart('.').ToUpperInvariant() }
    $generic = if ($IsDir) { $script:NKGenericDir } else { $script:NKGenericFile }
    if ($script:NKKinds.Count -ge 512) {
        if ($IsDir) { return $script:NKGenericDir }
        return [pscustomobject]@{ Key=$script:NKGenericFile.Key; Type=$fallback }
    }
    $key = $generic.Key
    $typeText = $fallback
    if ($script:NKShellInfo -eq $true) {
        $type = $null
        $arg = if ($IsDir) { $null } else { $ext }
        $bmp = [NeKan.ShellInfo]::Get($arg, $IsDir, [ref]$type)
        if ($null -ne $bmp) {
            $key = 's' + $ext
            [void]$script:NKIcons.Images.Add($key, $bmp)
        }
        if (![string]::IsNullOrWhiteSpace($type)) { $typeText = $type }
    }
    $kind = [pscustomobject]@{ Key=$key; Type=$typeText }
    $script:NKKinds[$ext] = $kind
    return $kind
}

function New-NKView {
    $script:NKTips = [Windows.Forms.ToolTip]::new()
    # Windows 10 이상의 기호 글꼴이 있으면 아이콘 기호, 없으면 짧은 글자로 표시
    $script:NKGlyphFont = $null
    foreach ($family in [Drawing.FontFamily]::Families) {
        if ($family.Name -eq 'Segoe MDL2 Assets') { $script:NKGlyphFont = [Drawing.Font]::new('Segoe MDL2 Assets', 10); break }
    }

    $script:NKRendering = $false
    $script:NKNavy = [Drawing.Color]::FromArgb(24,47,72)
    $script:NKAccent = [Drawing.Color]::FromArgb(0,119,114)
    $script:NKLight = [Drawing.Color]::FromArgb(238,244,249)
    $script:NKIdle = [Drawing.Color]::FromArgb(198,212,224)
    $script:NKIcons = [Windows.Forms.ImageList]::new()
    $script:NKIcons.ImageSize = [Drawing.Size]::new(16,16)
    $script:NKIcons.ColorDepth = 'Depth32Bit'
    foreach ($folder in @($true,$false)) {
        $bmp = [Drawing.Bitmap]::new(16,16)
        $g = [Drawing.Graphics]::FromImage($bmp)
        if ($folder) {
            $g.FillRectangle([Drawing.Brushes]::DarkGoldenrod,1,2,6,3)
            $g.FillRectangle([Drawing.Brushes]::Goldenrod,1,4,14,10)
            $g.FillRectangle([Drawing.Brushes]::Gold,1,6,14,8)
        } else {
            $g.FillRectangle([Drawing.Brushes]::AliceBlue,3,1,10,13)
            $g.DrawRectangle([Drawing.Pens]::SteelBlue,3,1,10,13)
            foreach ($y in 5,8,11) { $g.DrawLine([Drawing.Pens]::SteelBlue,5,$y,11,$y) }
        }
        $g.Dispose()
        if ($folder) { [void]$script:NKIcons.Images.Add('k<dir>', $bmp) } else { [void]$script:NKIcons.Images.Add('k<file>', $bmp) }
    }
    $bmp = [Drawing.Bitmap]::new(16,16)
    $g = [Drawing.Graphics]::FromImage($bmp)
    $g.FillRectangle([Drawing.Brushes]::Gainsboro,1,5,14,7)
    $g.DrawRectangle([Drawing.Pens]::DimGray,1,5,13,6)
    $g.FillRectangle([Drawing.Brushes]::LimeGreen,10,9,3,1)
    $g.Dispose()
    [void]$script:NKIcons.Images.Add('k<drive>', $bmp)
    $script:NKLayoutImages = New-NKLayoutImages
    $script:NKGenericDir = [pscustomobject]@{Key='k<dir>';Type='파일 폴더'}
    $script:NKGenericFile = [pscustomobject]@{Key='k<file>';Type='파일'}
    $script:NKKinds = [Collections.Generic.Dictionary[string,object]]::new()
    Initialize-NKShellInfo
    $script:NKForm = [Windows.Forms.Form]::new()
    $f = $script:NKForm
    $f.Text = '네칸 NeKan 2.9.5'
    $f.Font = [Drawing.Font]::new('맑은 고딕',9)
    $f.StartPosition = 'CenterScreen'
    $f.MinimumSize = [Drawing.Size]::new(760,540)
    $area = [Windows.Forms.Screen]::PrimaryScreen.WorkingArea
    $f.Size = [Drawing.Size]::new([Math]::Min(1280,$area.Width),[Math]::Min(800,$area.Height))
    $f.BackColor = $script:NKIdle
    $f.ForeColor = $script:NKNavy
    $top = New-NKControl Panel Top 940 46
    $top.BackColor = $script:NKNavy
    $top.ForeColor = 'White'
    $top.Padding = [Windows.Forms.Padding]::new(6,9,10,9)
    $brand = New-NKControl Label Left 108 28 '네칸  NeKan'
    $brand.Font = [Drawing.Font]::new('맑은 고딕',12,[Drawing.FontStyle]::Bold)
    $script:NKQuery = New-NKControl TextBox Fill 320 25
    $script:NKLocalFind = New-NKControl Button Right 80 28 '하위 검색'
    $script:NKFind = New-NKControl Button Right 50 28 '색인'
    $script:NKFullFind = New-NKControl Button Right 82 28 'FindAll 창'
    $script:NKWinFind = New-NKControl Button Right 96 28 '윈도우 검색'
    $script:NKTips.SetToolTip($script:NKLocalFind,'Ctrl+Shift+F  현재 폴더와 하위 폴더에서 직접 찾습니다.')
    $script:NKTips.SetToolTip($script:NKFind,'Ctrl+F  FindAll 색인에서 찾습니다.')
    $script:NKTips.SetToolTip($script:NKFullFind,'F4  FindAll 창을 엽니다. (색인 만들기 · 조건 검색, 별도 창)')
    $script:NKTips.SetToolTip($script:NKWinFind,'Ctrl+Shift+E  Windows 탐색기에서 검색합니다.')
    Set-NKSearchMode Search
    $script:NKLayoutButtons = [object[]]::new(4)
    $top.Controls.AddRange(@($script:NKQuery,$script:NKLocalFind,$script:NKFind,$script:NKFullFind,$script:NKWinFind))
    $script:NKLayoutMore = New-NKControl Button Left 22 28 '▾'
    $script:NKTips.SetToolTip($script:NKLayoutMore,'칸 배치 전체 보기')
    $top.Controls.Add($script:NKLayoutMore)
    for ($i=3;$i -ge 0;$i--) {
        $b = New-NKControl Button Left 46 28 "$($i+1)"
        $b.ImageList = $script:NKLayoutImages
        $b.TextImageRelation = 'ImageBeforeText'
        $b.ImageAlign = 'MiddleLeft'
        $script:NKLayoutButtons[$i] = $b
        $top.Controls.Add($b)
    }
    $top.Controls.Add($brand)
    $script:NKTools = New-NKControl FlowLayoutPanel Top 940 32
    $script:NKTools.BackColor = $script:NKLight
    $script:NKTools.AutoSize = $true
    $script:NKTools.AutoSizeMode = 'GrowAndShrink'
    $actions = [ordered]@{
        Copy='복사'; Cut='잘라내기'; Paste='붙여넣기'; Delete='삭제'; Rename='이름 변경'
        NewFolder='새 폴더'; CopyPath='경로 복사'; Explorer='탐색기'; Properties='속성'
        CopyTo='다른 칸 복사'; MoveTo='다른 칸 이동'; Favorites='즐겨찾기'
        MultiOpen='여러 경로 열기'; View='보기'; Tree='폴더 트리'; Help='도움말'
    }
    foreach ($key in $actions.Keys) {
        $b = New-NKControl Button None 48 30 $actions[$key]
        $b.Tag = $key
        $b.AutoSize = $true
        $script:NKTools.Controls.Add($b)
        if ($key -eq 'Help') { $script:NKTips.SetToolTip($b,'F1  빠른 도움말 (자세한 설명서는 도움말 창 아래 버튼)') }
    }
    $script:NKNotice = New-NKControl Label Bottom 940 26
    $script:NKNotice.TextAlign = 'MiddleLeft'
    $script:NKNotice.ForeColor = 'White'
    $script:NKNotice.BackColor = $script:NKNavy
    $script:NKViews = [object[]]::new(4)
    for ($i=0;$i -lt 4;$i++) { $script:NKViews[$i] = New-NKPaneView $i }
    $script:NKSharedTree = New-NKTree -1
    $script:NKTreeHost = New-NKControl Panel Left 220 600
    $script:NKTreeHost.BackColor = 'White'
    $script:NKTreeTitle = New-NKControl Label Top 220 24 '  폴더 트리'
    $script:NKTreeTitle.TextAlign = 'MiddleLeft'
    $script:NKTreeTitle.BackColor = $script:NKLight
    $script:NKTreeHost.Controls.AddRange(@($script:NKSharedTree.Tree,$script:NKTreeTitle))
    $script:NKTreeSplitter = [Windows.Forms.Splitter]::new()
    $script:NKTreeSplitter.Dock = 'Left'
    $script:NKTreeSplitter.Width = 5
    $script:NKTreeSplitter.MinSize = 120
    $script:NKTreeSplitter.MinExtra = 300
    $script:NKTreeSplitter.BackColor = $script:NKIdle
    $script:NKTreeSplitter.add_SplitterMoved({
        try {
            $script:NKSession.TreeWidth = [Math]::Max(120, [Math]::Min(600, $script:NKTreeHost.Width))
            Set-NKDirty
        } catch { Set-NKNotice $_.Exception.Message }
    })
    $script:NKLayoutHost = New-NKControl Panel Fill 940 600
    $script:NKLayoutSplits = [Collections.Generic.List[object]]::new()
    $f.Controls.AddRange(@($script:NKLayoutHost,$script:NKTreeSplitter,$script:NKTreeHost,$script:NKNotice,$script:NKTools,$top))
    Set-NKLayout
    $script:NKTreeHost.Width = $script:NKSession.TreeWidth
    $script:NKTreeHost.Visible = $script:NKTreeSplitter.Visible = ($script:NKSession.Tree -eq 'Shared')
    foreach ($v in $script:NKViews) { $v.TreeInfo.Tree.Width = $script:NKSession.PaneTreeWidth; $v.TreeInfo.Tree.Visible = $v.TreeSplitter.Visible = ($script:NKSession.Tree -eq 'Pane') }
    Update-NKColumns
    foreach ($i in 0..3) { Update-NKHeader $i }
}

function Add-NKLayoutNode($Node,$Parent) {
    if ($Node -is [int]) {
        $root = $script:NKViews[$Node].Root
        $root.Dock = 'Fill'
        $Parent.Controls.Add($root)
        return
    }
    $s = [Windows.Forms.SplitContainer]::new()
    $s.Dock = 'Fill'
    $s.Orientation = $Node.O
    $s.SplitterWidth = 6
    $s.BackColor = $script:NKIdle
    $Parent.Controls.Add($s)
    $k = $script:NKLayoutSplits.Count
    $ratio = Get-NKRatio $Node
    $saved = $null
    if ($script:NKSession.Splits.ContainsKey($script:NKLayoutBuildId)) { $saved = $script:NKSession.Splits[$script:NKLayoutBuildId] }
    if ($null -ne $saved -and $k -lt $saved.Count) { $ratio = [double]$saved[$k] }
    $s.Tag = $k
    $script:NKLayoutSplits.Add([pscustomobject]@{ Split=$s; Ratio=$ratio })
    $s.add_SplitterMoving({ $script:NKSplitDrag = $this })
    $s.add_SplitterMoved({
        if ([object]::ReferenceEquals($script:NKSplitDrag, $this)) {
            $script:NKSplitDrag = $null
            try { Save-NKSplitRatio $this } catch { Set-NKNotice $_.Exception.Message }
        }
    })
    Add-NKLayoutNode $Node.A $s.Panel1
    Add-NKLayoutNode $Node.B $s.Panel2
}

function Save-NKSplitRatio($Split) {
    $vertical = $Split.Orientation -eq 'Vertical'
    $total = $(if ($vertical) { $Split.Width } else { $Split.Height }) - $Split.SplitterWidth
    if ($total -le 0 -or $script:NKForm.WindowState -eq 'Minimized') { return }
    $r = [Math]::Round($Split.SplitterDistance / $total, 4)
    $r = [Math]::Max(0.05, [Math]::Min(0.95, $r))
    $id = $script:NKSession.Layout
    $k = [int]$Split.Tag
    if (!$script:NKSession.Splits.ContainsKey($id)) {
        $script:NKSession.Splits[$id] = [double[]]@($script:NKLayoutSplits | ForEach-Object { [Math]::Round([double]$_.Ratio, 4) })
    }
    $script:NKSession.Splits[$id][$k] = $r
    $script:NKLayoutSplits[$k].Ratio = $r
    Set-NKDirty
}

function Reset-NKSplitRatios {
    [void]$script:NKSession.Splits.Remove($script:NKSession.Layout)
    Set-NKLayout
    Set-NKDirty
    [void]$script:NKViews[$script:NKSession.Active].List.Focus()
}

function Set-NKSplitSizes {
    # 끌기가 취소돼 남은 표시가 있으면 지워, 프로그램이 옮긴 경계선을 저장하지 않게 한다.
    $script:NKSplitDrag = $null
    foreach ($e in $script:NKLayoutSplits) {
        $s = $e.Split
        $vertical = $s.Orientation -eq 'Vertical'
        $total = $(if ($vertical) { $s.Width } else { $s.Height }) - $s.SplitterWidth
        if ($total -le 0) { continue }
        $min = [Math]::Min($(if ($vertical) { 150 } else { 100 }), [Math]::Floor($total / 2))
        try {
            $s.Panel1MinSize = 0
            $s.Panel2MinSize = 0
            $s.SplitterDistance = [int][Math]::Max($min, [Math]::Min($total - $min, [Math]::Round($e.Ratio * $total)))
            $s.Panel1MinSize = $min
            $s.Panel2MinSize = $min
        } catch { }
        $s.PerformLayout()
    }
}

function Update-NKLayoutButtons {
    for ($i = 0; $i -lt 4; $i++) {
        $n = $i + 1
        $b = $script:NKLayoutButtons[$i]
        $b.BackColor = if ($n -eq $script:NKSession.Count) { $script:NKAccent } else { $script:NKNavy }
        $b.ForeColor = 'White'
        $variant = Get-NKLayout $script:NKSession.Variants[$n]
        if (!$variant) { $variant = Get-NKLayout $script:NKLayoutDefault[$n] }
        $b.ImageKey = $variant.Id
        $script:NKTips.SetToolTip($b, "${n}칸 · $($variant.Name)`n클릭: 이 배치로 전환 · 오른쪽 클릭 또는 ▾: 다른 배치 선택")
    }
}

function Set-NKLayout {
    $layout = Get-NKLayout $script:NKSession.Layout
    if (!$layout) { $layout = Get-NKLayout $script:NKLayoutDefault[$script:NKSession.Count] }
    $layoutHost = $script:NKLayoutHost
    $layoutHost.SuspendLayout()
    try {
        foreach ($v in $script:NKViews) { if ($v.Root.Parent) { $v.Root.Parent.Controls.Remove($v.Root) } }
        foreach ($e in $script:NKLayoutSplits) { $e.Split.Dispose() }
        $script:NKLayoutSplits.Clear()
        $layoutHost.Controls.Clear()
        $script:NKLayoutBuildId = $layout.Id
        Add-NKLayoutNode $layout.Tree $layoutHost
    } finally { $layoutHost.ResumeLayout($true) }
    # 창 크기를 먼저 반영해야 분할 비율이 실제 칸 크기로 계산된다.
    if ($script:NKForm) { $script:NKForm.PerformLayout() }
    $layoutHost.PerformLayout()
    Set-NKSplitSizes
    Update-NKLayoutButtons
}

function Update-NKHeader($Index) {
    $v = $script:NKViews[$Index]
    $p = $script:NKSession.Panes[$Index]
    $script:NKRendering = $true
    try {
        $pages = $v.Tabs.TabPages
        while ($pages.Count -gt $p.Tabs.Count) {
            $removed = $pages[$pages.Count-1]
            $pages.Remove($removed)
            $removed.Dispose()
        }
        for ($j=0;$j -lt $p.Tabs.Count;$j++) {
            $t = $p.Tabs[$j]
            if ($j -ge $pages.Count) { $pages.Add(' ') }
            $title = ($t.Path.TrimEnd('\') -split '\\')[-1]
            if ($title.Length -gt 18) { $title = $title.Substring(0,17)+'…' }
            $pages[$j].Text = $title.Replace('&','&&')
            $pages[$j].ToolTipText = $t.Path
            $pages[$j].Tag = $t.Id
        }
        $v.Tabs.SelectedIndex = $p.Selected
        $t = $p.Tabs[$p.Selected]
        if (!$v.Address.Focused -or $v.AddressTabId -ne $t.Id -or $v.Address.Text -eq $v.AddressPath) {
            $v.Address.Text = $t.Path
        }
        $v.AddressTabId = $t.Id
        $v.AddressPath = $t.Path
        if ($Index -eq $script:NKSession.Active) {
            $script:NKTips.SetToolTip($script:NKLocalFind,"Ctrl+Shift+F  $($Index+1)칸의 현재 폴더와 하위 폴더 검색`n$($t.Path)")
        }
        $results = Get-Variable -Name NKResults -Scope Script -ValueOnly -ErrorAction SilentlyContinue
        $v.Back.Enabled = $t.Back.Count -gt 0 -or ($null -ne $results -and $results.ContainsKey($Index))
        $v.Forward.Enabled = $t.Forward.Count -gt 0
        $v.CloseTab.Enabled = $p.Tabs.Count -gt 1
        $v.Root.BackColor = if ($Index -eq $script:NKSession.Active) { $script:NKAccent } else { $script:NKIdle }
        $v.Number.BackColor = $v.Root.BackColor
        $v.Number.ForeColor = if ($Index -eq $script:NKSession.Active) { 'White' } else { $script:NKNavy }
    } finally { $script:NKRendering = $false }
}

$script:NKColumnSync = $false

function Get-NKColumnWidth([string]$Key) {
    if ($script:NKSession.ColumnHidden -contains $Key) { return 0 }
    if ($script:NKSession.ColumnWidths.ContainsKey($Key)) { return [int]$script:NKSession.ColumnWidths[$Key] }
    return [int]($script:NKColumns | Where-Object { $_.Key -eq $Key }).Width
}

# 세션의 열 설정을 모든 칸에 적용한다. 숨긴 열로 정렬 중이면 이름 정렬로 돌린다.
function Update-NKColumns {
    $script:NKColumnSync = $true
    try {
        foreach ($v in $script:NKViews) {
            for ($j = 0; $j -lt $script:NKColumns.Count; $j++) {
                $w = Get-NKColumnWidth $script:NKColumns[$j].Key
                if ($v.List.Columns[$j].Width -ne $w) { $v.List.Columns[$j].Width = $w }
            }
            if ($script:NKSession.ColumnHidden -contains $script:NKColumns[$v.SortColumn].Key) {
                $v.SortColumn = 0
                $v.Descending = $false
                if ($null -ne $v.Rows) { Show-NKRows $v.Index $v.Rows $v.Message }
            }
        }
    } finally { $script:NKColumnSync = $false }
}

function Set-NKColumnVisible([string]$Key, [bool]$Visible) {
    if ($Key -eq 'Name' -or @($script:NKColumns | ForEach-Object { $_.Key }) -notcontains $Key) { return }
    $list = [Collections.Generic.List[string]]::new()
    foreach ($k in $script:NKSession.ColumnHidden) { if ($k -ne $Key) { $list.Add($k) } }
    if (!$Visible) { $list.Add($Key) }
    $script:NKSession.ColumnHidden = [string[]]$list.ToArray()
    Set-NKDirty
    Update-NKColumns
}

function Reset-NKColumns {
    $script:NKSession.ColumnHidden = [string[]]@()
    $script:NKSession.ColumnWidths = @{}
    Set-NKDirty
    Update-NKColumns
}

# 목록 위쪽 열 머리글의 높이(클라이언트 좌표). 머리글 오른쪽 클릭을 가려내는 데 쓴다.
function Get-NKHeaderHeight($List) {
    if ((Initialize-NKListEdit) -and [NeKan.ListEdit].GetMethod('HeaderHeight')) {
        $h = [NeKan.ListEdit]::HeaderHeight($List.Handle)
        if ($h -gt 0) { return $h }
    }
    if ($List.Items.Count -and $List.TopItem) { return $List.GetItemRect($List.TopItem.Index).Top }
    return $List.Font.Height + 10
}

function Show-NKRows($Index,$Rows,$Message) {
    $v = $script:NKViews[$Index]
    $v.FilterTimer.Stop()
    $v.Rows = $Rows
    $v.Message = $Message
    $terms = -split $v.Filter.Text
    if ($v.SortColumn -ge $script:NKColumns.Count) { $v.SortColumn = 0 }
    $column = $script:NKColumns[$v.SortColumn].Key
    $sortKey = if ($column -eq 'Type') { @{Expression={ (Get-NKKind $_.Name $_.IsDir).Type };Descending=$v.Descending} } else { @{Expression=$column;Descending=$v.Descending} }
    $shown = @($Rows | Where-Object {
        if ($null -eq $_) { return $false }
        foreach ($word in $terms) {
            if ($_.Name.IndexOf($word,[StringComparison]::OrdinalIgnoreCase) -lt 0) { return $false }
        }
        return $true
    })
    # 이름은 Windows 탐색기처럼 숫자를 수의 크기로 비교한다(1, 2, 10 순서). 폴더가 먼저 온다.
    $sorted = [Collections.Generic.List[object]]::new()
    if ($column -eq 'Name') {
        foreach ($group in $true,$false) {
            $part = [object[]]@(foreach ($r in $shown) { if ([bool]$r.IsDir -eq $group) { $r } })
            if ($part.Length) { $sorted.AddRange([object[]](Sort-NKByName $part -Descending:$v.Descending)) }
        }
    } elseif ($shown.Count) {
        # 같은 값끼리는 이름의 숫자 크기 순서를 따른다.
        $nat = [Collections.Generic.Dictionary[string,string]]::new([StringComparer]::Ordinal)
        $names = [string[]]@(foreach ($r in $shown) { [string]$r.Name })
        $keys = Get-NKNatKeys $names
        for ($j = 0; $j -lt $names.Length; $j++) { $nat[$names[$j]] = $keys[$j] }
        $sorted.AddRange([object[]]@($shown | Sort-Object @{Expression='IsDir';Descending=$true},$sortKey,@{Expression={ $nat[[string]$_.Name] }},Name))
    }
    $items = [Collections.Generic.List[Windows.Forms.ListViewItem]]::new()
    foreach ($r in $sorted) {
        $size = ''
        if (!$r.IsDir) {
            $size = if ($r.Size -ge 1GB) { '{0:N2} GB' -f ($r.Size/1GB) }
                elseif ($r.Size -ge 1MB) { '{0:N1} MB' -f ($r.Size/1MB) }
                elseif ($r.Size -ge 1KB) { '{0:N1} KB' -f ($r.Size/1KB) }
                else { '{0:N0} B' -f $r.Size }
        }
        # 캐시 적중은 함수 호출 없이 처리한다(폴더당 최대 20,000행).
        $kind = $null
        if ($r.IsDir) { $ext = '<dir>' } else { try { $ext = [IO.Path]::GetExtension($r.Name).ToLowerInvariant() } catch { $ext = '' } }
        if (!$script:NKKinds.TryGetValue([string]$ext,[ref]$kind)) { $kind = Get-NKKind $r.Name $r.IsDir }
        $created = if ($null -eq $r.Created) { '' } else { '{0:yyyy-MM-dd HH:mm}' -f $r.Created }
        $fields = [string[]]@($r.Name,$kind.Type,$size,('{0:yyyy-MM-dd HH:mm}' -f $r.Modified),$created,$r.ParentPath)
        $item = [Windows.Forms.ListViewItem]::new($fields)
        $item.ImageKey = $kind.Key
        $item.Tag = $r
        $item.ToolTipText = $r.FullPath
        $items.Add($item)
    }
    $v.List.BeginUpdate()
    try {
        $v.List.Items.Clear()
        if ($items.Count) { $v.List.Items.AddRange($items.ToArray()) }
        $labels = @($script:NKColumns | ForEach-Object { $_.Text })
        $labels[$v.SortColumn] += $(if ($v.Descending) { ' ▼' } else { ' ▲' })
        for ($j=0; $j -lt $labels.Count; $j++) { $v.List.Columns[$j].Text = $labels[$j] }
        $v.Status.Text = "  $($items.Count)개   $Message"
    } finally { $v.List.EndUpdate() }
}

function Set-NKNotice($Text) {
    $script:NKNotice.Text = "  $Text"
}

# Tree.ps1
# 폴더 트리. 노드 Name = 전체 경로(키, 대소문자 무시), Tag = 상태 객체. Name이 빈 노드는 '펼침 표시용' 임시 자식.
$script:NKTreeSyncing = $false
$script:NKTreeNoLoad = $false
$script:NKTreeLimit = 3000
$script:NKTreeCompare = [StringComparer]::CurrentCultureIgnoreCase
$script:NKTreeWorker = {
    param([string[]]$Paths)
    $ErrorActionPreference = 'Stop'
    $items = @{}
    $errors = @{}
    $excluded = [System.IO.FileAttributes]::Hidden -bor [System.IO.FileAttributes]::System
    foreach ($p in $Paths) {
        try {
            $names = [System.Collections.Generic.List[string]]::new()
            $more = $false
            $e = [System.IO.DirectoryInfo]::new($p).EnumerateDirectories().GetEnumerator()
            try {
                while ($e.MoveNext()) {
                    try {
                        $d = $e.Current
                        if (($d.Attributes -band $excluded) -ne 0) { continue }
                        if ($names.Count -ge 3000) { $more = $true; break }
                        $names.Add($d.Name)
                    } catch { }
                }
            } finally { $e.Dispose() }
            $arr = $names.ToArray()
            [Array]::Sort($arr, [System.StringComparer]::CurrentCultureIgnoreCase)
            $items[$p] = [pscustomobject]@{ Names = $arr; More = $more }
        } catch { $errors[$p] = $_.Exception.GetBaseException().Message }
    }
    [pscustomobject]@{ Ok = $true; Items = $items; Errors = $errors; Message = '' }
}

$script:NKQuickAccess = @()
$script:NKQuickWorker = {
    $ErrorActionPreference = 'Stop'
    $list = [System.Collections.Generic.List[object]]::new()
    $shell = New-Object -ComObject Shell.Application
    try {
        $ns = $shell.NameSpace('shell:::{679f85cb-0220-4080-b29b-5540cc05aab6}')
        if ($ns) {
            foreach ($it in @($ns.Items())) {
                try {
                    $p = [string]$it.Path
                    if ($it.IsFolder -and $p -match '^(?:[A-Za-z]:\\|\\\\[^\\]+\\[^\\]+)' -and $p -notmatch '\.(zip|cab|7z)\z') {
                        $list.Add([pscustomobject]@{ Name = [string]$it.Name; Path = $p })
                    }
                } catch { }
            }
        }
    } finally { [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($shell) }
    [pscustomobject]@{ Ok = $true; Items = $list.ToArray(); Message = '' }
}

function Start-NKQuickLoad {
    if ($script:NKTreeNoLoad) { return }
    try { Start-NKJob 'quick' $script:NKQuickWorker @() ([pscustomobject]@{ Kind = 'Quick' }) } catch { }
}

function Complete-NKQuickJob($Job) {
    $r = $Job.Result
    $items = @()
    if ($r) { $prop = $r.PSObject.Properties['Items']; if ($prop -and $prop.Value) { $items = @($prop.Value) } }
    $clean = [Collections.Generic.List[object]]::new()
    $seen = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    foreach ($q in $items) {
        try { $p = ConvertTo-NKPath $q.Path } catch { continue }
        if ($seen.Add($p)) { $clean.Add([pscustomobject]@{ Name = $(if ($q.Name) { $q.Name } else { ($p.TrimEnd('\') -split '\\')[-1] }); Path = $p }) }
    }
    $script:NKQuickAccess = $clean.ToArray()
    $trees = @($script:NKSharedTree) + @(foreach ($v in $script:NKViews) { $v.TreeInfo })
    foreach ($info in $trees) { if ($info -and $info.Ready) { Update-NKTreeQuick $info } }
}

# 'Windows 바로 가기' 묶음을 다시 만든다. 위치: '즐겨찾기' 묶음 뒤(없으면 특수 폴더 뒤), 드라이브 앞.
function Update-NKTreeQuick($Info) {
    $t = $Info.Tree
    $fk = Get-NKTreeFolderKey
    $t.BeginUpdate()
    try {
        $old = $t.Nodes.IndexOfKey('<quick>')
        if ($old -ge 0) { $t.Nodes.RemoveAt($old) }
        if (!$script:NKQuickAccess.Count) { return }
        $group = [Windows.Forms.TreeNode]::new('Windows 바로 가기')
        $group.Name = '<quick>'
        $group.ImageKey = $group.SelectedImageKey = $fk
        $group.ToolTipText = 'Windows 탐색기 빠른 액세스의 고정 · 자주 쓰는 폴더'
        $group.Tag = [pscustomobject]@{ Path = $null; Loaded = $true; Loading = $false }
        foreach ($q in $script:NKQuickAccess) { [void]$group.Nodes.Add((New-NKTreeNode $q.Name $q.Path $fk)) }
        $pos = $t.Nodes.IndexOfKey('<favorites>')
        if ($pos -lt 0) {
            $pos = -1
            for ($j = 0; $j -lt $t.Nodes.Count; $j++) { if ($t.Nodes[$j].ImageKey -ne 'k<drive>') { $pos = $j } else { break } }
        }
        $t.Nodes.Insert($pos + 1, $group)
        $group.Expand()
    } finally { $t.EndUpdate() }
}

function Get-NKPathChain([string]$Path) {
    $chain = [Collections.Generic.List[string]]::new()
    $p = ConvertTo-NKPath $Path
    while ($p) { $chain.Insert(0, $p); $p = Get-NKParent $p }
    return , $chain.ToArray()
}

function Get-NKRootText([string]$Path) {
    if ($Path -match '^[A-Z]:\\$') {
        $type = ''
        try { $type = ([IO.DriveInfo]::new($Path)).DriveType.ToString() } catch { }
        $label = @{ Fixed='로컬 디스크'; Network='네트워크 드라이브'; Removable='이동식 디스크'; CDRom='CD 드라이브' }[$type]
        if ($label) { return '{0} ({1})' -f $label, $Path.Substring(0,2) }
        return $Path.Substring(0,2)
    }
    return $Path
}

function New-NKTreeNode([string]$Text, [string]$Path, [string]$ImageKey) {
    $n = [Windows.Forms.TreeNode]::new($Text)
    $n.Name = $Path
    $n.ImageKey = $n.SelectedImageKey = $ImageKey
    $n.ToolTipText = $Path
    $n.Tag = [pscustomobject]@{ Path = $Path; Loaded = $false; Loading = $false }
    $dummy = [Windows.Forms.TreeNode]::new('…')
    $dummy.ForeColor = [Drawing.Color]::Gray
    [void]$n.Nodes.Add($dummy)
    return $n
}

function Get-NKTreeFolderKey { (Get-NKKind '' $true).Key }

function Test-NKTreeOnPath([string]$Current, [string]$Path) {
    if (!$Current -or !$Path) { return $false }
    if ($Current.Equals($Path, [StringComparison]::OrdinalIgnoreCase)) { return $true }
    return $Current.StartsWith($Path.TrimEnd('\') + '\', [StringComparison]::OrdinalIgnoreCase)
}

function Get-NKTreeInfo([int]$Owner) {
    if ($Owner -lt 0) { return $script:NKSharedTree }
    return $script:NKViews[$Owner].TreeInfo
}

function Initialize-NKTreeRoots($Info) {
    $t = $Info.Tree
    $fk = Get-NKTreeFolderKey
    $t.BeginUpdate()
    try {
        $t.Nodes.Clear()
        $special = [ordered]@{ DesktopDirectory='바탕 화면'; MyDocuments='문서'; UserProfile='사용자 폴더' }
        foreach ($key in $special.Keys) {
            try {
                $p = [Environment]::GetFolderPath($key, 'DoNotVerify')
                if ($p) { [void]$t.Nodes.Add((New-NKTreeNode $special[$key] (ConvertTo-NKPath $p) $fk)) }
            } catch { }
        }
        $favorites = @()
        try { $favorites = @(Get-NKFavorites) } catch { }
        if ($favorites.Count) {
            $group = [Windows.Forms.TreeNode]::new('즐겨찾기')
            $group.Name = '<favorites>'
            $group.ImageKey = $group.SelectedImageKey = $fk
            $group.Tag = [pscustomobject]@{ Path = $null; Loaded = $true; Loading = $false }
            foreach ($p in $favorites) { [void]$group.Nodes.Add((New-NKTreeNode ($p.TrimEnd('\') -split '\\')[-1] $p $fk)) }
            [void]$t.Nodes.Add($group)
            $group.Expand()
        }
        foreach ($d in [Environment]::GetLogicalDrives()) {
            try {
                $p = ConvertTo-NKPath $d
                [void]$t.Nodes.Add((New-NKTreeNode (Get-NKRootText $p) $p 'k<drive>'))
            } catch { }
        }
    } finally { $t.EndUpdate() }
    Update-NKTreeQuick $Info
    $Info.Ready = $true
}

function Compare-NKTreeText([string]$A, [string]$B) {
    $k = Get-NKNatKeys $A,$B
    $script:NKTreeCompare.Compare($k[0], $k[1])
}

function Add-NKTreeChildSorted($Parent, $Child) {
    $nodes = $Parent.Nodes
    for ($j = $nodes.Count - 1; $j -ge 0; $j--) { if (!$nodes[$j].Name) { $nodes.RemoveAt($j) } }
    $pos = $nodes.Count
    for ($j = 0; $j -lt $nodes.Count; $j++) {
        if ((Compare-NKTreeText $nodes[$j].Text $Child.Text) -gt 0) { $pos = $j; break }
    }
    $nodes.Insert($pos, $Child)
}

# 경로까지 노드를 만들고(형제는 나중에 채움) 펼쳐서 선택한다. 선택한 노드를 돌려준다.
function Show-NKTreePath($Info, [string]$Path) {
    $t = $Info.Tree
    if (!$Info.Ready) { Initialize-NKTreeRoots $Info }
    $chain = Get-NKPathChain $Path
    $Info.Path = $chain[-1]
    $fk = Get-NKTreeFolderKey
    $toLoad = [Collections.Generic.List[object]]::new()
    $node = $null
    $script:NKTreeSyncing = $true
    $t.BeginUpdate()
    try {
        for ($k = 0; $k -lt $chain.Count; $k++) {
            $p = $chain[$k]
            # if 식으로 받으면 PowerShell이 목록을 풀어 노드 하나(또는 배열)가 되므로 직접 대입한다.
            if ($null -eq $node) { $nodes = $t.Nodes } else { $nodes = $node.Nodes }
            $idx = $nodes.IndexOfKey($p)
            if ($idx -ge 0) { $child = $nodes[$idx] }
            elseif ($null -eq $node) {
                $child = New-NKTreeNode (Get-NKRootText $p) $p 'k<drive>'
                [void]$t.Nodes.Add($child)
            } else {
                $child = New-NKTreeNode ([IO.Path]::GetFileName($p)) $p $fk
                Add-NKTreeChildSorted $node $child
            }
            if ($null -ne $node) {
                if (!$node.Tag.Loaded -and !$node.Tag.Loading) { $toLoad.Add($node) }
                if (!$node.IsExpanded) { $node.Expand() }
            }
            $node = $child
        }
        $t.SelectedNode = $node
        $node.EnsureVisible()
    } finally {
        $t.EndUpdate()
        $script:NKTreeSyncing = $false
    }
    if ($toLoad.Count) { Start-NKTreeLoad $Info $toLoad.ToArray() "tree$($Info.Owner)" }
    return $node
}

function Start-NKTreeLoad($Info, [object[]]$Nodes, [string]$Key) {
    if ($script:NKTreeNoLoad -or !$Nodes.Count) { return }
    $batch = $Key -eq "tree$($Info.Owner)"
    if ($batch -and $Info.Batch) { foreach ($n in $Info.Batch.Nodes) { if ($n.Tag) { $n.Tag.Loading = $false } } }
    foreach ($n in $Nodes) { $n.Tag.Loading = $true }
    $ctx = [pscustomobject]@{ Kind = 'Tree'; Info = $Info; Nodes = $Nodes }
    try {
        Start-NKJob $Key $script:NKTreeWorker @(, [string[]]@($Nodes | ForEach-Object { $_.Tag.Path })) $ctx
        if ($batch) { $Info.Batch = $ctx }
    } catch {
        foreach ($n in $Nodes) { $n.Tag.Loading = $false }
        Set-NKNotice "폴더 트리를 불러오지 못했습니다. $($_.Exception.Message)"
    }
}

# 하위 폴더 목록으로 자식 노드를 맞춘다. 펼친 하위 구조와 현재 경로 위의 노드는 유지한다.
function Set-NKTreeChildren($Info, $Node, [string[]]$Names, [bool]$More = $false) {
    $t = $Node.TreeView
    if (!$t -or !$Node.Tag -or !$Node.Tag.Path) { return }
    $arr = @($Names | Where-Object { $_ })
    if ($arr.Count -gt $script:NKTreeLimit) { $arr = $arr[0..($script:NKTreeLimit - 1)]; $More = $true }
    $arr = [string[]]$arr
    if ($arr.Length -gt 1) { [Array]::Sort([Array](Get-NKNatKeys $arr), [Array]$arr, [Collections.IComparer]$script:NKTreeCompare) }
    $base = $Node.Tag.Path.TrimEnd('\')
    $existing = @($Node.Nodes | Where-Object { $_.Name })
    # 이미 같은 목록이면 건드리지 않는다.
    if ($Node.Tag.Loaded -and $existing.Count -eq $arr.Count -and $Node.Nodes.Count -eq $arr.Count) {
        $same = $true
        for ($j = 0; $j -lt $arr.Count; $j++) { if ($existing[$j].Text -cne $arr[$j]) { $same = $false; break } }
        if ($same) { $Node.Tag.Loading = $false; return }
    }
    $kept = [Collections.Generic.Dictionary[string,object]]::new([StringComparer]::OrdinalIgnoreCase)
    foreach ($c in $existing) { $kept[$c.Name] = $c }
    $wanted = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    $fk = Get-NKTreeFolderKey
    $list = [Collections.Generic.List[object]]::new()
    foreach ($name in $arr) {
        $p = "$base\$name"
        [void]$wanted.Add($p)
        if ($kept.ContainsKey($p)) { $list.Add($kept[$p]) } else { $list.Add((New-NKTreeNode $name $p $fk)) }
    }
    # 목록에 없지만(숨김 폴더 등) 현재 경로 위에 있는 노드는 남긴다.
    foreach ($c in $existing) {
        if ($wanted.Contains($c.Name) -or !(Test-NKTreeOnPath $Info.Path $c.Name)) { continue }
        $pos = $list.Count
        for ($j = 0; $j -lt $list.Count; $j++) { if ((Compare-NKTreeText $list[$j].Text $c.Text) -gt 0) { $pos = $j; break } }
        $list.Insert($pos, $c)
    }
    if ($More) {
        $note = [Windows.Forms.TreeNode]::new("… $($script:NKTreeLimit)개까지만 표시")
        $note.ForeColor = [Drawing.Color]::Gray
        $note.Name = ''
        $list.Add($note)
    }
    # 다시 붙이는 노드의 펼침 상태를 기억했다가 되살린다.
    $expanded = [Collections.Generic.List[object]]::new()
    $stack = [Collections.Generic.Stack[object]]::new()
    foreach ($c in $existing) { $stack.Push($c) }
    while ($stack.Count) {
        $c = $stack.Pop()
        if (!$c.IsExpanded) { continue }
        $expanded.Add($c)
        foreach ($g in $c.Nodes) { if ($g.Name) { $stack.Push($g) } }
    }
    $selected = $t.SelectedNode
    $script:NKTreeSyncing = $true
    $t.BeginUpdate()
    try {
        $Node.Nodes.Clear()
        if ($list.Count) { $Node.Nodes.AddRange([Windows.Forms.TreeNode[]]$list.ToArray()) }
        $Node.Tag.Loaded = $true
        $Node.Tag.Loading = $false
        foreach ($c in ($expanded | Sort-Object { $_.Level })) { if ($c.TreeView) { $c.Expand() } }
        if ($selected -and $selected.TreeView -and $t.SelectedNode -ne $selected) { $t.SelectedNode = $selected }
    } finally {
        $t.EndUpdate()
        $script:NKTreeSyncing = $false
    }
}

function Complete-NKTreeJob($Job) {
    $ctx = $Job.Context
    $info = $ctx.Info
    if ([object]::ReferenceEquals($info.Batch, $ctx)) { $info.Batch = $null }
    $r = $Job.Result
    $items = $null
    $errors = $null
    if ($r) {
        $prop = $r.PSObject.Properties['Items']
        if ($prop) { $items = $prop.Value }
        $prop = $r.PSObject.Properties['Errors']
        if ($prop) { $errors = $prop.Value }
    }
    foreach ($node in $ctx.Nodes) {
        if (!$node.Tag) { continue }
        $node.Tag.Loading = $false
        if (!$node.TreeView) { continue }
        $p = $node.Tag.Path
        if ($items -and $items.ContainsKey($p)) {
            Set-NKTreeChildren $info $node $items[$p].Names $items[$p].More
        } elseif ($errors -and $errors.ContainsKey($p)) {
            $node.ToolTipText = "$p`n열 수 없음 · $($errors[$p])"
            Set-NKTreeChildren $info $node @() $false
        } elseif ($node.Nodes.Count -eq 1 -and !$node.Nodes[0].Name) {
            $node.Nodes[0].Text = '…'
        }
    }
}

# 칸의 현재 폴더를 그 칸을 보여 주는 트리에 반영한다. Names가 있으면 그 폴더의 하위 폴더로 채운다.
function Sync-NKTreesForPane([int]$Index, $Names = $null) {
    $s = $script:NKSession
    if (!$s -or $s.Tree -eq 'Off' -or !$script:NKViews) { return }
    $path = (Get-NKCurrentTab $Index).Path
    $targets = @()
    if ($s.Tree -eq 'Shared' -and $Index -eq $s.Active) { $targets = @($script:NKSharedTree) }
    if ($s.Tree -eq 'Pane') { $targets = @($script:NKViews[$Index].TreeInfo) }
    foreach ($info in $targets) {
        $node = Show-NKTreePath $info $path
        if ($null -ne $Names -and $node) { Set-NKTreeChildren $info $node ([string[]]@($Names)) }
    }
    if ($s.Tree -eq 'Shared' -and $script:NKTreeTitle) { $script:NKTreeTitle.Text = "  폴더 트리 · $($s.Active + 1)칸" }
}

function Invoke-NKTreeOpen($Info, $Node, [bool]$NewTab) {
    if (!$Node -or !$Node.Tag -or !$Node.Tag.Path) { return }
    $index = if ($Info.Owner -lt 0) { $script:NKSession.Active } else { $Info.Owner }
    Set-NKActive $index
    if ($NewTab) { Open-NKTab $index $Node.Tag.Path } else { Navigate-NK $index $Node.Tag.Path }
}

function New-NKTreeMenu($Info) {
    $menu = [Windows.Forms.ContextMenuStrip]::new()
    $menu.Tag = $Info
    $entries = [ordered]@{ Open='열기'; OpenTab='새 탭에서 열기'; CopyPath='경로 복사'; Reload='하위 폴더 새로 고침'; Rebuild='트리 처음부터 다시 만들기' }
    foreach ($key in $entries.Keys) {
        $item = $menu.Items.Add($entries[$key])
        $item.Tag = $key
        $item.add_Click({
            try {
                $info = $this.Owner.Tag
                $node = $info.MenuNode
                switch ($this.Tag) {
                    'Open' { Invoke-NKTreeOpen $info $node $false }
                    'OpenTab' { Invoke-NKTreeOpen $info $node $true }
                    'CopyPath' { if ($node -and $node.Tag.Path) { [Windows.Forms.Clipboard]::SetText($node.Tag.Path) } }
                    'Reload' {
                        if ($node -and $node.Tag.Path) {
                            $node.Tag.Loaded = $false
                            Start-NKTreeLoad $info @($node) "tree$($info.Owner)|$($node.Tag.Path)"
                        }
                    }
                    'Rebuild' {
                        Start-NKQuickLoad
                        Initialize-NKTreeRoots $info
                        if ($info.Path) { [void](Show-NKTreePath $info $info.Path) }
                    }
                }
            } catch { Set-NKNotice $_.Exception.Message }
        })
    }
    return $menu
}

function New-NKTree([int]$Owner) {
    $t = [Windows.Forms.TreeView]::new()
    $t.Dock = 'Fill'
    $t.BorderStyle = 'None'
    $t.HideSelection = $false
    $t.ShowLines = $false
    $t.FullRowSelect = $true
    $t.HotTracking = $true
    $t.ShowNodeToolTips = $true
    $t.ItemHeight = 20
    $t.ImageList = $script:NKIcons
    $t.Tag = $Owner
    $info = [pscustomobject]@{ Owner = $Owner; Tree = $t; Ready = $false; Path = ''; Batch = $null; MenuNode = $null; Menu = $null }
    $info.Menu = New-NKTreeMenu $info
    $t.add_BeforeExpand({
        param($sender,$e)
        try {
            $n = $e.Node
            $tag = $n.Tag
            if ($script:NKTreeSyncing -or !$tag -or !$tag.Path -or $tag.Loaded -or $tag.Loading) { return }
            $info = Get-NKTreeInfo ([int]$sender.Tag)
            if ($n.Nodes.Count -eq 1 -and !$n.Nodes[0].Name) { $n.Nodes[0].Text = '불러오는 중…' }
            Start-NKTreeLoad $info @($n) "tree$($info.Owner)|$($tag.Path)"
        } catch { Set-NKNotice $_.Exception.Message }
    })
    $t.add_NodeMouseClick({
        param($sender,$e)
        try {
            if ($sender.HitTest($e.Location).Location -eq 'PlusMinus') { return }
            $info = Get-NKTreeInfo ([int]$sender.Tag)
            if ($e.Button -eq 'Left') { Invoke-NKTreeOpen $info $e.Node $false }
            elseif ($e.Button -eq 'Middle') { Invoke-NKTreeOpen $info $e.Node $true }
            elseif ($e.Button -eq 'Right') {
                $info.MenuNode = $e.Node
                $hasPath = [bool]($e.Node.Tag -and $e.Node.Tag.Path)
                foreach ($item in $info.Menu.Items) { $item.Enabled = $hasPath -or $item.Tag -eq 'Rebuild' }
                $info.Menu.Show($sender, $e.Location)
            }
        } catch { Set-NKNotice $_.Exception.Message }
    })
    $t.add_KeyDown({
        param($sender,$e)
        try {
            if ($e.KeyCode -ne 'Return' -or !$sender.SelectedNode) { return }
            $e.SuppressKeyPress = $true
            Invoke-NKTreeOpen (Get-NKTreeInfo ([int]$sender.Tag)) $sender.SelectedNode ([bool]$e.Control)
        } catch { Set-NKNotice $_.Exception.Message }
    })
    return $info
}

function Set-NKTreeMode([string]$Mode) {
    if ($Mode -notin 'Off','Shared','Pane') { return }
    $script:NKSession.Tree = $Mode
    Set-NKDirty
    Update-NKTreeVisibility
}

function Update-NKTreeVisibility {
    $mode = $script:NKSession.Tree
    $script:NKTreeHost.Width = $script:NKSession.TreeWidth
    $script:NKTreeHost.Visible = $script:NKTreeSplitter.Visible = ($mode -eq 'Shared')
    foreach ($v in $script:NKViews) {
        $v.TreeInfo.Tree.Width = $script:NKSession.PaneTreeWidth
        $v.TreeInfo.Tree.Visible = $v.TreeSplitter.Visible = ($mode -eq 'Pane')
    }
    if ($script:NKForm) { $script:NKForm.PerformLayout() }
    Set-NKSplitSizes
    if ($mode -eq 'Shared') { Sync-NKTreesForPane $script:NKSession.Active }
    elseif ($mode -eq 'Pane') { foreach ($i in (Get-NKVisiblePanes)) { Sync-NKTreesForPane $i } }
}

# Help.ps1
$script:NKHelpForm = $null
$script:NKIconPath = $null
# 자세한 도움말 원본 (도움말을 열 때 %LOCALAPPDATA%\NeKan\help 에 풀어 놓는다)
$script:NKHelpFiles = [ordered]@{
    'index.html' = @'
<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>첫 쪽 · 네칸 도움말</title>
<link rel="stylesheet" href="style.css">
</head>
<body>
<header class="top"><a class="brand" href="index.html">네칸 NeKan 도움말</a><span class="ver">버전 2.9.5</span>
<nav><a href="index.html">첫 쪽</a><a href="01-start.html">시작하기</a><a href="09-keys.html">단축키</a><a href="11-trouble.html">문제 해결</a></nav></header>
<div class="wrap">
<aside class="toc"><b>차례</b><ol><li><a href="01-start.html">설치와 실행</a></li><li><a href="02-screen.html">화면 구성</a></li><li><a href="03-layout.html">칸과 배치</a></li><li><a href="04-tabs.html">탭</a></li><li><a href="05-tree.html">폴더 트리와 즐겨찾기</a></li><li><a href="06-files.html">파일 작업</a></li><li><a href="07-list.html">목록 · 열 · 정렬 · 거르기</a></li><li><a href="08-search.html">검색과 FindAll</a></li><li><a href="09-keys.html">단축키와 마우스</a></li><li><a href="10-settings.html">설정 저장과 초기화</a></li><li><a href="11-trouble.html">문제 해결</a></li></ol><p style="margin-top:14px"><a href="index.html">← 도움말 첫 쪽</a></p></aside>
<main>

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
<a class="card" href="01-start.html"><b>1. 설치와 실행</b><span>받은 파일 하나로 실행하고 바탕 화면 아이콘을 만드는 방법</span></a>
<a class="card" href="02-screen.html"><b>2. 화면 구성</b><span>창의 각 부분이 하는 일</span></a>
<a class="card" href="03-layout.html"><b>3. 칸과 배치</b><span>칸 수와 모양을 바꾸고 칸 크기를 조절하는 방법</span></a>
<a class="card" href="04-tabs.html"><b>4. 탭</b><span>한 칸에서 여러 폴더를 탭으로 오가는 방법</span></a>
<a class="card" href="05-tree.html"><b>5. 폴더 트리와 즐겨찾기</b><span>나무 모양 폴더 목록, 즐겨찾기, Windows 바로 가기 쓰는 법</span></a>
<a class="card" href="06-files.html"><b>6. 파일 작업</b><span>복사 · 이동 · 이름 바꾸기 · 새 폴더 · 삭제</span></a>
<a class="card" href="07-list.html"><b>7. 목록 · 열 · 정렬 · 거르기</b><span>보일 열 고르기, 정렬, 목록 거르기, 보기 방식</span></a>
<a class="card" href="08-search.html"><b>8. 검색과 FindAll</b><span>네 가지 찾기 방법과 FindAll 창 쓰는 법</span></a>
<a class="card" href="09-keys.html"><b>9. 단축키와 마우스</b><span>모든 단축키와 마우스 동작 한눈에 보기</span></a>
<a class="card" href="10-settings.html"><b>10. 설정 저장과 초기화</b><span>무엇이 어디에 저장되는지, 처음 상태로 돌리는 법</span></a>
<a class="card" href="11-trouble.html"><b>11. 문제 해결</b><span>실행이 안 될 때, 이상하게 동작할 때</span></a>
</div>

<h2>이 도움말 보는 법</h2>
<ul>
<li>네칸에서 <kbd>F1</kbd> → 빠른 도움말 창의 <b>자세한 도움말 열기</b>를 누르면 이 쪽이 열립니다.</li>
<li>설명서는 네칸 파일 안에 들어 있어 따로 받을 파일이 없고, 인터넷 연결도 필요 없습니다. 열 때마다 <code>%LOCALAPPDATA%\NeKan\help</code>에 풀어 놓고 브라우저로 엽니다.</li>
<li>각 쪽 아래의 '이전 · 다음'으로 차례대로 읽을 수 있습니다.</li>
</ul>
<p style="color:#666;font-size:13px">네칸 2.9.5 기준 설명서입니다.</p>

</main>
</div>
</body>
</html>
'@
    '01-start.html' = @'
<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>설치와 실행 · 네칸 도움말</title>
<link rel="stylesheet" href="style.css">
</head>
<body>
<header class="top"><a class="brand" href="index.html">네칸 NeKan 도움말</a><span class="ver">버전 2.9.5</span>
<nav><a href="index.html">첫 쪽</a><a href="01-start.html">시작하기</a><a href="09-keys.html">단축키</a><a href="11-trouble.html">문제 해결</a></nav></header>
<div class="wrap">
<aside class="toc"><b>차례</b><ol><li class="on"><a href="01-start.html">설치와 실행</a></li><li><a href="02-screen.html">화면 구성</a></li><li><a href="03-layout.html">칸과 배치</a></li><li><a href="04-tabs.html">탭</a></li><li><a href="05-tree.html">폴더 트리와 즐겨찾기</a></li><li><a href="06-files.html">파일 작업</a></li><li><a href="07-list.html">목록 · 열 · 정렬 · 거르기</a></li><li><a href="08-search.html">검색과 FindAll</a></li><li><a href="09-keys.html">단축키와 마우스</a></li><li><a href="10-settings.html">설정 저장과 초기화</a></li><li><a href="11-trouble.html">문제 해결</a></li></ol><p style="margin-top:14px"><a href="index.html">← 도움말 첫 쪽</a></p></aside>
<main>
<h1>1. 설치와 실행</h1>
<p class="lead">설치 과정은 없습니다. 받은 파일 하나의 확장자를 바꾸고 <b>PowerShell에서 실행</b>을 누르면 됩니다. 이 설명서도 그 파일 안에 들어 있습니다.</p>

<h2>준비물</h2>
<ul>
<li>Windows 10 또는 Windows 11 (Windows에 기본으로 들어 있는 Windows PowerShell 5.1로 실행됩니다)</li>
<li>따로 설치할 프로그램은 없습니다. 관리자 권한도 필요 없습니다.</li>
<li>드라이브 전체를 찾는 <b>FindAll</b>(파일 이름 색인 검색 프로그램)도 이 파일 하나에 들어 있습니다. 따로 받을 것이 없습니다. → <a href="08-search.html">검색과 FindAll</a></li>
</ul>

<h2>처음 실행하기</h2>
<ol class="steps">
<li>받은 파일(예: <code>NeKan-v2.9.5.txt</code>)을 계속 둘 폴더로 옮깁니다. (예: <code>문서\NeKan</code>) 다운로드 폴더에 두었다가 정리하면서 지우는 일이 없도록 하기 위해서입니다.</li>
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
<footer class="pager"><a href="index.html">← 첫 쪽</a><a href="02-screen.html">화면 구성 →</a></footer>
</main>
</div>
</body>
</html>
'@
    '02-screen.html' = @'
<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>화면 구성 · 네칸 도움말</title>
<link rel="stylesheet" href="style.css">
</head>
<body>
<header class="top"><a class="brand" href="index.html">네칸 NeKan 도움말</a><span class="ver">버전 2.9.5</span>
<nav><a href="index.html">첫 쪽</a><a href="01-start.html">시작하기</a><a href="09-keys.html">단축키</a><a href="11-trouble.html">문제 해결</a></nav></header>
<div class="wrap">
<aside class="toc"><b>차례</b><ol><li><a href="01-start.html">설치와 실행</a></li><li class="on"><a href="02-screen.html">화면 구성</a></li><li><a href="03-layout.html">칸과 배치</a></li><li><a href="04-tabs.html">탭</a></li><li><a href="05-tree.html">폴더 트리와 즐겨찾기</a></li><li><a href="06-files.html">파일 작업</a></li><li><a href="07-list.html">목록 · 열 · 정렬 · 거르기</a></li><li><a href="08-search.html">검색과 FindAll</a></li><li><a href="09-keys.html">단축키와 마우스</a></li><li><a href="10-settings.html">설정 저장과 초기화</a></li><li><a href="11-trouble.html">문제 해결</a></li></ol><p style="margin-top:14px"><a href="index.html">← 도움말 첫 쪽</a></p></aside>
<main>
<h1>2. 화면 구성</h1>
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
     <div class="pb">← → ↑ <span class="addr">C:\업무</span> <span class="n">7</span> ↻ <span class="chip" style="border:1px solid #c5cedb">필터</span> <span class="n">8</span></div>
     <div class="lst"><div class="hd">이름 · 형식 · 크기 · 수정 날짜 <span class="n">9</span></div>보고서.xlsx<br>회의록.docx</div>
     <div class="st">2개 항목 <span class="n">10</span></div></div>
   <div class="pane"><div class="ph"><span class="num">2</span><span class="tab">다운로드</span></div><div class="lst">…</div></div>
   <div class="pane"><div class="ph"><span class="num">3</span><span class="tab">문서</span></div><div class="lst">…</div></div>
   <div class="pane"><div class="ph"><span class="num">4</span><span class="tab">D:\</span></div><div class="lst">…</div></div>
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
<footer class="pager"><a href="01-start.html">← 설치와 실행</a><a href="03-layout.html">칸과 배치 →</a></footer>
</main>
</div>
</body>
</html>
'@
    '03-layout.html' = @'
<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>칸과 배치 · 네칸 도움말</title>
<link rel="stylesheet" href="style.css">
</head>
<body>
<header class="top"><a class="brand" href="index.html">네칸 NeKan 도움말</a><span class="ver">버전 2.9.5</span>
<nav><a href="index.html">첫 쪽</a><a href="01-start.html">시작하기</a><a href="09-keys.html">단축키</a><a href="11-trouble.html">문제 해결</a></nav></header>
<div class="wrap">
<aside class="toc"><b>차례</b><ol><li><a href="01-start.html">설치와 실행</a></li><li><a href="02-screen.html">화면 구성</a></li><li class="on"><a href="03-layout.html">칸과 배치</a></li><li><a href="04-tabs.html">탭</a></li><li><a href="05-tree.html">폴더 트리와 즐겨찾기</a></li><li><a href="06-files.html">파일 작업</a></li><li><a href="07-list.html">목록 · 열 · 정렬 · 거르기</a></li><li><a href="08-search.html">검색과 FindAll</a></li><li><a href="09-keys.html">단축키와 마우스</a></li><li><a href="10-settings.html">설정 저장과 초기화</a></li><li><a href="11-trouble.html">문제 해결</a></li></ol><p style="margin-top:14px"><a href="index.html">← 도움말 첫 쪽</a></p></aside>
<main>
<h1>3. 칸과 배치</h1>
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
<footer class="pager"><a href="02-screen.html">← 화면 구성</a><a href="04-tabs.html">탭 →</a></footer>
</main>
</div>
</body>
</html>
'@
    '04-tabs.html' = @'
<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>탭 · 네칸 도움말</title>
<link rel="stylesheet" href="style.css">
</head>
<body>
<header class="top"><a class="brand" href="index.html">네칸 NeKan 도움말</a><span class="ver">버전 2.9.5</span>
<nav><a href="index.html">첫 쪽</a><a href="01-start.html">시작하기</a><a href="09-keys.html">단축키</a><a href="11-trouble.html">문제 해결</a></nav></header>
<div class="wrap">
<aside class="toc"><b>차례</b><ol><li><a href="01-start.html">설치와 실행</a></li><li><a href="02-screen.html">화면 구성</a></li><li><a href="03-layout.html">칸과 배치</a></li><li class="on"><a href="04-tabs.html">탭</a></li><li><a href="05-tree.html">폴더 트리와 즐겨찾기</a></li><li><a href="06-files.html">파일 작업</a></li><li><a href="07-list.html">목록 · 열 · 정렬 · 거르기</a></li><li><a href="08-search.html">검색과 FindAll</a></li><li><a href="09-keys.html">단축키와 마우스</a></li><li><a href="10-settings.html">설정 저장과 초기화</a></li><li><a href="11-trouble.html">문제 해결</a></li></ol><p style="margin-top:14px"><a href="index.html">← 도움말 첫 쪽</a></p></aside>
<main>
<h1>4. 탭</h1>
<p class="lead">칸마다 탭을 여러 개 열 수 있습니다. 탭 하나가 폴더 하나입니다.</p>

<h2>탭 열기 · 닫기 · 옮겨 다니기</h2>
<table>
<tr><th>하고 싶은 일</th><th>마우스</th><th>키보드</th></tr>
<tr><td>새 탭 열기</td><td>탭 줄의 빈 곳 클릭, 또는 <b>+</b> 버튼</td><td><kbd>Ctrl</kbd> + <kbd>T</kbd></td></tr>
<tr><td>폴더를 새 탭으로 열기</td><td>폴더를 마우스 가운데 버튼으로 클릭</td><td><kbd>Ctrl</kbd> + <kbd>Enter</kbd></td></tr>
<tr><td>탭 닫기</td><td>탭을 가운데 버튼으로 클릭, 또는 <b>×</b> 버튼</td><td><kbd>Ctrl</kbd> + <kbd>W</kbd></td></tr>
<tr><td>방금 닫은 탭 다시 열기</td><td></td><td><kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>T</kbd> (그 칸에서 마지막으로 닫은 탭)</td></tr>
<tr><td>다음 탭 / 이전 탭</td><td>탭 클릭</td><td><kbd>Ctrl</kbd> + <kbd>Tab</kbd> / <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>Tab</kbd></td></tr>
</table>
<p>칸에 탭이 하나만 남으면 × 버튼은 눌리지 않습니다. 칸마다 탭이 적어도 하나는 있어야 하기 때문입니다.</p>

<h2>새 탭에 무엇을 보여 줄지 고르기</h2>
<p>탭 줄의 빈 곳이나 + 버튼을 <b>오른쪽 클릭</b>하면 고를 수 있습니다. 도구 줄 <b>보기 → 새 탭에 보여줄 폴더</b>에도 있습니다.</p>
<table>
<tr><th>선택</th><th>새 탭에 열리는 폴더</th></tr>
<tr><td>현재 폴더 (기본값)</td><td>지금 보고 있는 폴더를 하나 더 엽니다.</td></tr>
<tr><td>사용자 폴더</td><td><code>C:\Users\내이름</code></td></tr>
<tr><td>바탕 화면 · 문서</td><td>Windows의 바탕 화면 · 문서 폴더</td></tr>
<tr><td>지정 폴더</td><td>'다른 폴더 지정…'으로 골라 둔 폴더 (예: 자주 쓰는 공유 폴더)</td></tr>
</table>

<h2>여러 폴더를 한 번에 탭으로 열기</h2>
<p>도구 줄 <b>여러 경로 열기</b>를 누르고, 한 줄에 경로를 하나씩 적은 뒤 <b>새 탭으로 열기</b>를 누르면 각각 새 탭으로 열립니다. 메일이나 문서에 적힌 경로 여러 개를 한꺼번에 열 때 편합니다.</p>
<pre>C:\업무\2026
\\서버\공유\자료
D:\사진</pre>

<h2>탭은 저장됩니다</h2>
<p>네칸을 닫을 때 열려 있던 칸, 탭, 선택한 탭이 저장되어 다음 실행 때 그대로 열립니다.</p>
<footer class="pager"><a href="03-layout.html">← 칸과 배치</a><a href="05-tree.html">폴더 트리와 즐겨찾기 →</a></footer>
</main>
</div>
</body>
</html>
'@
    '05-tree.html' = @'
<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>폴더 트리와 즐겨찾기 · 네칸 도움말</title>
<link rel="stylesheet" href="style.css">
</head>
<body>
<header class="top"><a class="brand" href="index.html">네칸 NeKan 도움말</a><span class="ver">버전 2.9.5</span>
<nav><a href="index.html">첫 쪽</a><a href="01-start.html">시작하기</a><a href="09-keys.html">단축키</a><a href="11-trouble.html">문제 해결</a></nav></header>
<div class="wrap">
<aside class="toc"><b>차례</b><ol><li><a href="01-start.html">설치와 실행</a></li><li><a href="02-screen.html">화면 구성</a></li><li><a href="03-layout.html">칸과 배치</a></li><li><a href="04-tabs.html">탭</a></li><li class="on"><a href="05-tree.html">폴더 트리와 즐겨찾기</a></li><li><a href="06-files.html">파일 작업</a></li><li><a href="07-list.html">목록 · 열 · 정렬 · 거르기</a></li><li><a href="08-search.html">검색과 FindAll</a></li><li><a href="09-keys.html">단축키와 마우스</a></li><li><a href="10-settings.html">설정 저장과 초기화</a></li><li><a href="11-trouble.html">문제 해결</a></li></ol><p style="margin-top:14px"><a href="index.html">← 도움말 첫 쪽</a></p></aside>
<main>
<h1>5. 폴더 트리와 즐겨찾기</h1>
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
<tr><td><kbd>Enter</kbd></td><td>트리에서 고른 폴더로 이동합니다.</td></tr>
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
<footer class="pager"><a href="04-tabs.html">← 탭</a><a href="06-files.html">파일 작업 →</a></footer>
</main>
</div>
</body>
</html>
'@
    '06-files.html' = @'
<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>파일 작업 · 네칸 도움말</title>
<link rel="stylesheet" href="style.css">
</head>
<body>
<header class="top"><a class="brand" href="index.html">네칸 NeKan 도움말</a><span class="ver">버전 2.9.5</span>
<nav><a href="index.html">첫 쪽</a><a href="01-start.html">시작하기</a><a href="09-keys.html">단축키</a><a href="11-trouble.html">문제 해결</a></nav></header>
<div class="wrap">
<aside class="toc"><b>차례</b><ol><li><a href="01-start.html">설치와 실행</a></li><li><a href="02-screen.html">화면 구성</a></li><li><a href="03-layout.html">칸과 배치</a></li><li><a href="04-tabs.html">탭</a></li><li><a href="05-tree.html">폴더 트리와 즐겨찾기</a></li><li class="on"><a href="06-files.html">파일 작업</a></li><li><a href="07-list.html">목록 · 열 · 정렬 · 거르기</a></li><li><a href="08-search.html">검색과 FindAll</a></li><li><a href="09-keys.html">단축키와 마우스</a></li><li><a href="10-settings.html">설정 저장과 초기화</a></li><li><a href="11-trouble.html">문제 해결</a></li></ol><p style="margin-top:14px"><a href="index.html">← 도움말 첫 쪽</a></p></aside>
<main>
<h1>6. 파일 작업</h1>
<p class="lead">파일 작업은 Windows 탐색기와 같은 방식으로 처리됩니다. 같은 이름이 있으면 Windows의 확인 창이 뜨고, 지운 파일은 휴지통으로 갑니다.</p>

<h2>복사와 이동</h2>
<table>
<tr><th>방법</th><th>어떻게</th></tr>
<tr><td>끌어다 놓기</td><td>파일을 다른 칸 목록으로 끌어다 놓으면 <b>복사</b>, <kbd>Shift</kbd>를 누른 채 놓으면 <b>이동</b>입니다. Windows 탐색기나 바탕 화면과도 서로 끌어다 놓을 수 있습니다.</td></tr>
<tr><td>복사 · 붙여넣기</td><td><kbd>Ctrl</kbd> + <kbd>C</kbd>(복사) 또는 <kbd>Ctrl</kbd> + <kbd>X</kbd>(잘라내기) → 다른 칸 선택 → <kbd>Ctrl</kbd> + <kbd>V</kbd>(붙여넣기). Windows 탐색기와 클립보드를 같이 씁니다.</td></tr>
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
<p><kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>N</kbd> 또는 칸 버튼의 새 폴더를 누르면 '새 폴더'가 바로 만들어지고, 이름을 고칠 수 있는 상태가 됩니다. 이름을 입력하고 <kbd>Enter</kbd>를 누르세요. 같은 이름이 있으면 '새 폴더 (2)'처럼 번호가 붙습니다.</p>

<h2>삭제</h2>
<p><kbd>Delete</kbd>를 누르면 Windows 확인 창이 뜨고, 지운 항목은 <b>휴지통</b>으로 갑니다. 실수했다면 휴지통에서 되살릴 수 있습니다. (네트워크 공유 폴더처럼 휴지통이 없는 곳은 Windows가 바로 지운다고 알려 줍니다.)</p>

<h2>그 밖의 작업</h2>
<table>
<tr><th>작업</th><th>방법</th><th>설명</th></tr>
<tr><td>열기</td><td>두 번 클릭, <kbd>Enter</kbd></td><td>폴더는 그 칸에서 열고, 문서와 이미지(pdf · txt · csv · 오피스 · 한글 · 그림 파일)는 연결된 프로그램으로 엽니다. 프로그램(.exe 등)은 보안상 실행하지 않습니다.</td></tr>
<tr><td>바로가기(.lnk) 열기</td><td>두 번 클릭</td><td>폴더 바로가기는 그 폴더로 이동하고, 문서 · 이미지 바로가기는 대상 문서를 엽니다. 프로그램 바로가기와 실행 인수가 붙은 바로가기는 보안상 열지 않으니, <b>탐색기에서 위치 열기</b>로 Windows에서 여세요.</td></tr>
<tr><td>경로 복사</td><td><kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>C</kbd>, 도구 줄</td><td>선택한 항목의 전체 경로를 복사합니다. 아무것도 고르지 않으면 지금 폴더 경로를 복사합니다.</td></tr>
<tr><td>속성</td><td><kbd>Alt</kbd> + <kbd>Enter</kbd>, 도구 줄</td><td>Windows 속성 창을 엽니다.</td></tr>
<tr><td>탐색기</td><td>도구 줄</td><td>지금 폴더를 Windows 탐색기로 엽니다.</td></tr>
<tr><td>탐색기에서 열기</td><td>오른쪽 클릭 메뉴</td><td>고른 폴더를 Windows 탐색기로 엽니다. 파일을 골랐으면 그 파일이 있는 폴더를 열고 파일을 선택해 둡니다. 아무것도 안 골랐으면 지금 폴더를 엽니다.</td></tr>
<tr><td>탐색기에서 위치 열기</td><td>오른쪽 클릭 메뉴</td><td>고른 항목(파일이든 폴더든)이 들어 있는 폴더를 Windows 탐색기로 열고 그 항목을 선택해 둡니다. 검색 결과에서도 됩니다.</td></tr>
<tr><td>위치 열기</td><td>오른쪽 클릭 메뉴</td><td>검색 결과에서 그 파일이 있는 폴더로 이동합니다.</td></tr>
<tr><td>오른쪽 클릭 메뉴</td><td>목록에서 오른쪽 클릭</td><td>위 작업을 모두 모아 둔 메뉴입니다.</td></tr>
</table>
<div class="box warn"><p>검색 결과 목록에서는 붙여넣기 · 새 폴더 · 이름 바꾸기 · 삭제 · 이동을 할 수 없습니다. 먼저 <b>위치 열기</b>로 실제 폴더를 연 다음 하세요.</p></div>
<footer class="pager"><a href="05-tree.html">← 폴더 트리와 즐겨찾기</a><a href="07-list.html">목록 · 열 · 정렬 · 거르기 →</a></footer>
</main>
</div>
</body>
</html>
'@
    '07-list.html' = @'
<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>목록 · 열 · 정렬 · 거르기 · 네칸 도움말</title>
<link rel="stylesheet" href="style.css">
</head>
<body>
<header class="top"><a class="brand" href="index.html">네칸 NeKan 도움말</a><span class="ver">버전 2.9.5</span>
<nav><a href="index.html">첫 쪽</a><a href="01-start.html">시작하기</a><a href="09-keys.html">단축키</a><a href="11-trouble.html">문제 해결</a></nav></header>
<div class="wrap">
<aside class="toc"><b>차례</b><ol><li><a href="01-start.html">설치와 실행</a></li><li><a href="02-screen.html">화면 구성</a></li><li><a href="03-layout.html">칸과 배치</a></li><li><a href="04-tabs.html">탭</a></li><li><a href="05-tree.html">폴더 트리와 즐겨찾기</a></li><li><a href="06-files.html">파일 작업</a></li><li class="on"><a href="07-list.html">목록 · 열 · 정렬 · 거르기</a></li><li><a href="08-search.html">검색과 FindAll</a></li><li><a href="09-keys.html">단축키와 마우스</a></li><li><a href="10-settings.html">설정 저장과 초기화</a></li><li><a href="11-trouble.html">문제 해결</a></li></ol><p style="margin-top:14px"><a href="index.html">← 도움말 첫 쪽</a></p></aside>
<main>
<h1>7. 목록 · 열 · 정렬 · 거르기</h1>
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
<footer class="pager"><a href="06-files.html">← 파일 작업</a><a href="08-search.html">검색과 FindAll →</a></footer>
</main>
</div>
</body>
</html>
'@
    '08-search.html' = @'
<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>검색과 FindAll · 네칸 도움말</title>
<link rel="stylesheet" href="style.css">
</head>
<body>
<header class="top"><a class="brand" href="index.html">네칸 NeKan 도움말</a><span class="ver">버전 2.9.5</span>
<nav><a href="index.html">첫 쪽</a><a href="01-start.html">시작하기</a><a href="09-keys.html">단축키</a><a href="11-trouble.html">문제 해결</a></nav></header>
<div class="wrap">
<aside class="toc"><b>차례</b><ol><li><a href="01-start.html">설치와 실행</a></li><li><a href="02-screen.html">화면 구성</a></li><li><a href="03-layout.html">칸과 배치</a></li><li><a href="04-tabs.html">탭</a></li><li><a href="05-tree.html">폴더 트리와 즐겨찾기</a></li><li><a href="06-files.html">파일 작업</a></li><li><a href="07-list.html">목록 · 열 · 정렬 · 거르기</a></li><li class="on"><a href="08-search.html">검색과 FindAll</a></li><li><a href="09-keys.html">단축키와 마우스</a></li><li><a href="10-settings.html">설정 저장과 초기화</a></li><li><a href="11-trouble.html">문제 해결</a></li></ol><p style="margin-top:14px"><a href="index.html">← 도움말 첫 쪽</a></p></aside>
<main>
<h1>8. 검색과 FindAll</h1>
<p class="lead">위쪽 검색칸에 찾을 말을 넣고, 상황에 맞는 버튼을 누릅니다.</p>

<h2>네 가지 찾기 방법</h2>
<table>
<tr><th>버튼</th><th>단축키</th><th>어디서 찾나</th><th>이럴 때</th></tr>
<tr><td><b>하위 검색</b></td><td><kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>F</kbd></td><td>선택한 칸의 지금 폴더와 그 아래 모든 폴더를 직접 뒤집니다.</td><td>폴더 범위가 분명할 때. 색인이 없어도 됩니다.</td></tr>
<tr><td><b>색인</b></td><td><kbd>Ctrl</kbd> + <kbd>F</kbd></td><td>FindAll 창이 미리 만들어 둔 색인(파일 목록)에서 찾습니다.</td><td>드라이브 전체에서 아주 빠르게 찾을 때. 색인이 있어야 합니다.</td></tr>
<tr><td><b>FindAll 창</b></td><td><kbd>F4</kbd></td><td>확장자 · 기간 · 범위 같은 조건을 정해 찾는 별도 창입니다. 색인도 이 창이 만듭니다.</td><td>조건을 자세히 걸어 찾거나, 색인을 만들거나, 결과를 파일로 내보낼 때.</td></tr>
<tr><td><b>윈도우 검색</b></td><td><kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>E</kbd></td><td>Windows 탐색기의 검색으로 넘깁니다.</td><td>파일 내용까지 찾는 Windows 검색을 쓰고 싶을 때.</td></tr>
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
<li>네칸이 꺼내 둔 <code>%LOCALAPPDATA%\NeKan\FindAll.ps1</code>은 FindAll 단독 실행 파일과 같습니다. FindAll만 쓰고 싶은 분은 이 파일을 실행해도 됩니다.</li>
</ul>
<footer class="pager"><a href="07-list.html">← 목록 · 열 · 정렬 · 거르기</a><a href="09-keys.html">단축키와 마우스 →</a></footer>
</main>
</div>
</body>
</html>
'@
    '09-keys.html' = @'
<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>단축키와 마우스 · 네칸 도움말</title>
<link rel="stylesheet" href="style.css">
</head>
<body>
<header class="top"><a class="brand" href="index.html">네칸 NeKan 도움말</a><span class="ver">버전 2.9.5</span>
<nav><a href="index.html">첫 쪽</a><a href="01-start.html">시작하기</a><a href="09-keys.html">단축키</a><a href="11-trouble.html">문제 해결</a></nav></header>
<div class="wrap">
<aside class="toc"><b>차례</b><ol><li><a href="01-start.html">설치와 실행</a></li><li><a href="02-screen.html">화면 구성</a></li><li><a href="03-layout.html">칸과 배치</a></li><li><a href="04-tabs.html">탭</a></li><li><a href="05-tree.html">폴더 트리와 즐겨찾기</a></li><li><a href="06-files.html">파일 작업</a></li><li><a href="07-list.html">목록 · 열 · 정렬 · 거르기</a></li><li><a href="08-search.html">검색과 FindAll</a></li><li class="on"><a href="09-keys.html">단축키와 마우스</a></li><li><a href="10-settings.html">설정 저장과 초기화</a></li><li><a href="11-trouble.html">문제 해결</a></li></ol><p style="margin-top:14px"><a href="index.html">← 도움말 첫 쪽</a></p></aside>
<main>
<h1>9. 단축키와 마우스</h1>
<p class="lead">인쇄해서 옆에 두고 쓰기 좋게 한 쪽에 모았습니다. (브라우저에서 <kbd>Ctrl</kbd>+<kbd>P</kbd>로 인쇄하면 메뉴는 빠지고 내용만 나옵니다.)</p>

<h2>칸 · 이동</h2>
<table>
<tr><th>키</th><th>하는 일</th></tr>
<tr><td class="k"><kbd>Alt</kbd> + <kbd>1</kbd> ~ <kbd>Alt</kbd> + <kbd>4</kbd></td><td>1~4번 칸 고르기</td></tr>
<tr><td class="k"><kbd>F6</kbd></td><td>다음 칸으로</td></tr>
<tr><td class="k"><kbd>Ctrl</kbd> + <kbd>L</kbd> 또는 <kbd>Alt</kbd> + <kbd>D</kbd></td><td>주소창으로 가기</td></tr>
<tr><td class="k"><kbd>Alt</kbd> + <kbd>←</kbd> / <kbd>Alt</kbd> + <kbd>→</kbd></td><td>뒤로 / 앞으로</td></tr>
<tr><td class="k"><kbd>Alt</kbd> + <kbd>↑</kbd> 또는 <kbd>Backspace</kbd></td><td>상위 폴더</td></tr>
<tr><td class="k"><kbd>F5</kbd></td><td>새로 고침</td></tr>
</table>

<h2>탭</h2>
<table>
<tr><th>키</th><th>하는 일</th></tr>
<tr><td class="k"><kbd>Ctrl</kbd> + <kbd>T</kbd></td><td>새 탭</td></tr>
<tr><td class="k"><kbd>Ctrl</kbd> + <kbd>W</kbd></td><td>탭 닫기</td></tr>
<tr><td class="k"><kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>T</kbd></td><td>이 칸에서 방금 닫은 탭 다시 열기</td></tr>
<tr><td class="k"><kbd>Ctrl</kbd> + <kbd>Tab</kbd> / <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>Tab</kbd></td><td>다음 탭 / 이전 탭</td></tr>
<tr><td class="k"><kbd>Ctrl</kbd> + <kbd>Enter</kbd></td><td>고른 폴더를 새 탭으로 열기</td></tr>
</table>

<h2>파일</h2>
<table>
<tr><th>키</th><th>하는 일</th></tr>
<tr><td class="k"><kbd>Enter</kbd></td><td>열기</td></tr>
<tr><td class="k"><kbd>Ctrl</kbd> + <kbd>A</kbd></td><td>전체 선택</td></tr>
<tr><td class="k"><kbd>Ctrl</kbd> + <kbd>C</kbd> / <kbd>Ctrl</kbd> + <kbd>X</kbd> / <kbd>Ctrl</kbd> + <kbd>V</kbd></td><td>복사 / 잘라내기 / 붙여넣기</td></tr>
<tr><td class="k"><kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>N</kbd></td><td>새 폴더</td></tr>
<tr><td class="k"><kbd>F2</kbd></td><td>이름 바꾸기 (목록에서 바로)</td></tr>
<tr><td class="k"><kbd>Delete</kbd></td><td>삭제 (휴지통)</td></tr>
<tr><td class="k"><kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>C</kbd></td><td>경로 복사</td></tr>
<tr><td class="k"><kbd>Alt</kbd> + <kbd>Enter</kbd></td><td>속성</td></tr>
</table>

<h2>찾기 · 거르기</h2>
<table>
<tr><th>키</th><th>하는 일</th></tr>
<tr><td class="k"><kbd>F3</kbd></td><td>목록 거르기 칸으로</td></tr>
<tr><td class="k"><kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>F</kbd></td><td>하위 검색 (현재 폴더와 그 아래)</td></tr>
<tr><td class="k"><kbd>Ctrl</kbd> + <kbd>F</kbd></td><td>색인 검색</td></tr>
<tr><td class="k"><kbd>F4</kbd></td><td>FindAll 창 열기 (이미 열려 있으면 앞으로 가져와 검색어 넘기기)</td></tr>
<tr><td class="k"><kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>E</kbd></td><td>Windows 탐색기 검색</td></tr>
<tr><td class="k"><kbd>Esc</kbd></td><td>검색 멈춤 → 거르기 지움 → 검색 결과에서 원래 폴더로 (상황에 따라 차례로)</td></tr>
</table>

<h2>도움말</h2>
<table>
<tr><th>키</th><th>하는 일</th></tr>
<tr><td class="k"><kbd>F1</kbd></td><td>빠른 도움말 창 열기. 빠른 도움말 창에서 한 번 더 누르면 이 자세한 도움말이 열립니다.</td></tr>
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
<footer class="pager"><a href="08-search.html">← 검색과 FindAll</a><a href="10-settings.html">설정 저장과 초기화 →</a></footer>
</main>
</div>
</body>
</html>
'@
    '10-settings.html' = @'
<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>설정 저장과 초기화 · 네칸 도움말</title>
<link rel="stylesheet" href="style.css">
</head>
<body>
<header class="top"><a class="brand" href="index.html">네칸 NeKan 도움말</a><span class="ver">버전 2.9.5</span>
<nav><a href="index.html">첫 쪽</a><a href="01-start.html">시작하기</a><a href="09-keys.html">단축키</a><a href="11-trouble.html">문제 해결</a></nav></header>
<div class="wrap">
<aside class="toc"><b>차례</b><ol><li><a href="01-start.html">설치와 실행</a></li><li><a href="02-screen.html">화면 구성</a></li><li><a href="03-layout.html">칸과 배치</a></li><li><a href="04-tabs.html">탭</a></li><li><a href="05-tree.html">폴더 트리와 즐겨찾기</a></li><li><a href="06-files.html">파일 작업</a></li><li><a href="07-list.html">목록 · 열 · 정렬 · 거르기</a></li><li><a href="08-search.html">검색과 FindAll</a></li><li><a href="09-keys.html">단축키와 마우스</a></li><li class="on"><a href="10-settings.html">설정 저장과 초기화</a></li><li><a href="11-trouble.html">문제 해결</a></li></ol><p style="margin-top:14px"><a href="index.html">← 도움말 첫 쪽</a></p></aside>
<main>
<h1>10. 설정 저장과 초기화</h1>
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
<tr><td><code>%LOCALAPPDATA%\NeKan\session.json</code></td><td>칸 · 탭 · 배치 · 트리 · 열 설정, FindAll 함께 열기</td></tr>
<tr><td><code>%LOCALAPPDATA%\NeKan\favorites.json</code></td><td>즐겨찾기 목록</td></tr>
<tr><td><code>%LOCALAPPDATA%\NeKan\NeKan.ico</code></td><td>작업 표시줄 · 바로 가기 아이콘 (지워도 다시 만들어집니다)</td></tr>
<tr><td><code>%LOCALAPPDATA%\NeKan\help\</code></td><td>자세한 도움말을 열 때 풀어 놓는 문서 (지워도 다시 만들어집니다)</td></tr>
<tr><td><code>%LOCALAPPDATA%\NeKan\FindAll.ps1</code></td><td>네칸 안에 든 FindAll을 꺼내 둔 파일 (F4를 누를 때마다 확인해 다시 만듭니다)</td></tr>
<tr><td><code>%LOCALAPPDATA%\NeKan\link\</code></td><td>네칸과 FindAll이 주고받는 짧은 요청 파일 (지워도 됩니다)</td></tr>
<tr><td><code>%LOCALAPPDATA%\findall\</code></td><td>FindAll 색인과 검색 범위 설정 (FindAll 창이 만든 것)</td></tr>
</table>
<p><code>%LOCALAPPDATA%</code>는 보통 <code>C:\Users\내이름\AppData\Local</code>입니다. Windows 탐색기 주소창(또는 시작 → 실행)에 <code>%LOCALAPPDATA%\NeKan</code>을 그대로 넣으면 바로 열립니다. 네칸 주소창에는 실제 경로(C:\Users\…)를 넣어야 합니다.</p>

<h2>처음 상태로 돌리기</h2>
<ol class="steps">
<li>네칸을 닫습니다.</li>
<li><code>%LOCALAPPDATA%\NeKan</code> 폴더를 엽니다.</li>
<li><code>session.json</code>을 지웁니다. (즐겨찾기도 지우려면 <code>favorites.json</code>도 지웁니다.)</li>
<li>네칸을 다시 실행하면 처음 설치한 상태로 열리고, 빠른 도움말도 다시 뜹니다.</li>
</ol>
<div class="box"><p>설정 파일이 손상되어 읽을 수 없을 때는 네칸이 기본 설정으로 시작하고 알림 줄에 안내를 띄웁니다. 직접 지우지 않아도 됩니다.</p></div>

<h2>다른 컴퓨터로 옮기기</h2>
<p>네칸 파일을 복사하고, 설정까지 옮기려면 위의 <code>session.json</code>과 <code>favorites.json</code>도 새 컴퓨터의 같은 위치에 복사합니다. 새 컴퓨터에 없는 드라이브나 폴더를 가리키던 탭은 열리지 않으니 닫거나 다른 폴더로 옮기면 됩니다.</p>
<footer class="pager"><a href="09-keys.html">← 단축키와 마우스</a><a href="11-trouble.html">문제 해결 →</a></footer>
</main>
</div>
</body>
</html>
'@
    '11-trouble.html' = @'
<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>문제 해결 · 네칸 도움말</title>
<link rel="stylesheet" href="style.css">
</head>
<body>
<header class="top"><a class="brand" href="index.html">네칸 NeKan 도움말</a><span class="ver">버전 2.9.5</span>
<nav><a href="index.html">첫 쪽</a><a href="01-start.html">시작하기</a><a href="09-keys.html">단축키</a><a href="11-trouble.html">문제 해결</a></nav></header>
<div class="wrap">
<aside class="toc"><b>차례</b><ol><li><a href="01-start.html">설치와 실행</a></li><li><a href="02-screen.html">화면 구성</a></li><li><a href="03-layout.html">칸과 배치</a></li><li><a href="04-tabs.html">탭</a></li><li><a href="05-tree.html">폴더 트리와 즐겨찾기</a></li><li><a href="06-files.html">파일 작업</a></li><li><a href="07-list.html">목록 · 열 · 정렬 · 거르기</a></li><li><a href="08-search.html">검색과 FindAll</a></li><li><a href="09-keys.html">단축키와 마우스</a></li><li><a href="10-settings.html">설정 저장과 초기화</a></li><li class="on"><a href="11-trouble.html">문제 해결</a></li></ol><p style="margin-top:14px"><a href="index.html">← 도움말 첫 쪽</a></p></aside>
<main>
<h1>11. 문제 해결</h1>
<p class="lead">아래에서 증상을 찾아보세요. 해결이 안 되면 아래 '자체 점검' 결과 화면을 사진으로 찍어 파일을 보내 준 분께 전달해 주세요.</p>

<h2>명령으로 실행하기 · 자체 점검</h2>
<p>'PowerShell에서 실행' 메뉴가 안 되거나, 원인을 확인하고 싶을 때 씁니다.</p>
<ol class="steps">
<li>NeKan 파일이 있는 폴더를 탐색기로 엽니다.</li>
<li>탐색기 주소창을 클릭해 <code>powershell</code>을 입력하고 <kbd>Enter</kbd>를 누릅니다. 그 폴더에서 파란(또는 검은) PowerShell 창이 열립니다.</li>
<li>아래 명령 중 하나를 붙여 넣고 <kbd>Enter</kbd>를 누릅니다. 파일 이름이 다르면 <code>NeKan-v2.9.5.ps1</code> 부분을 실제 이름으로 바꿉니다.</li>
</ol>
<table>
<tr><th>목적</th><th>명령</th></tr>
<tr><td>실행</td><td><code>powershell -NoProfile -STA -ExecutionPolicy Bypass -File .\NeKan-v2.9.5.ps1</code></td></tr>
<tr><td>자체 점검</td><td><code>powershell -NoProfile -STA -ExecutionPolicy Bypass -File .\NeKan-v2.9.5.ps1 -SelfTest</code></td></tr>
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
<tr><td><kbd>F4</kbd>를 눌러도 FindAll 창이 안 뜸 · 'FindAll 창이 15초 안에 뜨지 않았습니다' · '시작되자마자 끝났습니다'</td><td>보안 정책이 네칸에서 PowerShell을 새로 띄우는 것을 막았을 수 있습니다. 이때도 FindAll은 따로 쓸 수 있습니다. <code>%LOCALAPPDATA%\NeKan\FindAll.ps1</code>을 오른쪽 클릭 → <b>PowerShell에서 실행</b>으로 띄워 쓰세요. 그렇게 해도 안 뜨면 나오는 오류 문구를 확인하세요.</td></tr>
<tr><td>FindAll을 닫으려는데 '색인이 진행 중입니다'</td><td>색인을 만드는 중입니다. <b>아니요</b>를 누르고 창을 최소화해 두면 계속 만듭니다. 닫아도 이미 만든 색인은 남고, 만들던 것은 다음에 열 때 다시 만듭니다.</td></tr>
<tr><td>색인 결과의 만든 날짜가 비어 있음</td><td>예전 형식의 색인입니다. FindAll 창을 열어 두면 색인을 새 형식으로 다시 만들고, 그 뒤에는 채워집니다.</td></tr>
<tr><td>예전 FindAll이 '색인 손상'이라며 색인을 다시 만듦</td><td>2.9.3부터 든 FindAll(vF9.4)은 색인을 새 형식으로 만들어서, 예전 FindAll은 읽지 못합니다. 따로 쓰던 FindAll 파일도 새 버전으로 바꾸세요.</td></tr>
<tr><td>FindAll 결과를 두 번 클릭했더니 파일이 열림</td><td>FindAll을 따로 실행한 경우입니다. 결과를 오른쪽 클릭 → <b>네칸에서 위치 열기</b>를 쓰세요. (네칸이 켜져 있어야 합니다.)</td></tr>
<tr><td>화면 배치가 꼬였거나 처음 상태로 돌리고 싶음</td><td><a href="10-settings.html">설정 저장과 초기화</a>를 따라 session.json을 지웁니다.</td></tr>
<tr><td>자세한 도움말이 안 열림</td><td>네칸이 도움말을 <code>%LOCALAPPDATA%\NeKan\help</code>에 풀어 놓고 브라우저로 엽니다. 브라우저가 안 뜨면 그 폴더의 <code>index.html</code>을 직접 두 번 클릭하세요.</td></tr>
</table>

<h2>오류를 알릴 때 같이 보내면 좋은 것</h2>
<ul>
<li>자체 점검 결과 화면 또는 오류 창 사진</li>
<li>알림 줄(창 맨 아래)에 나온 문장</li>
<li>무엇을 했을 때 생겼는지 (예: '공유 폴더를 2번 칸으로 끌었을 때')</li>
<li>Windows 버전 (시작 → 설정 → 시스템 → 정보)</li>
</ul>
<footer class="pager"><a href="10-settings.html">← 설정 저장과 초기화</a><a href="index.html">첫 쪽으로 →</a></footer>
</main>
</div>
</body>
</html>
'@
    'style.css' = @'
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
'@
}
$script:NKQuickHelp = @'
# 네칸은 이런 프로그램입니다
한 창에 폴더를 최대 4칸까지 나란히 띄워 놓고 살펴보고, 복사하고, 옮기는 파일 탐색기입니다.
칸마다 탭을 여러 개 열 수 있고, 닫을 때의 칸 · 탭 · 크기는 다음에 실행하면 그대로 돌아옵니다.

# 처음 1분
1. 위쪽 1 · 2 · 3 · 4 버튼으로 칸 수를 고릅니다. ▾ 버튼(또는 숫자 버튼 오른쪽 클릭)에는 '위 1 + 아래 2' 같은 배치가 더 있습니다.
2. 쓰고 싶은 칸을 한 번 클릭해 고릅니다. 고른 칸은 테두리와 칸 번호 색이 바뀝니다.
3. 칸 위쪽 주소창을 클릭하면 경로 전체가 선택됩니다. 폴더 경로를 넣고 Enter를 누르거나, 맨 왼쪽 폴더 트리에서 폴더를 클릭합니다.
4. 파일을 다른 칸으로 끌어다 놓으면 복사, Shift를 누른 채 놓으면 이동합니다.
5. 아래 '바탕 화면 바로 가기' 버튼을 한 번 누르면, 다음부터는 바탕 화면 아이콘으로 바로 실행합니다.

# 자주 쓰는 동작
- 새 탭 : 탭 줄의 빈 곳을 클릭하거나 Ctrl+T
- 탭 닫기 : 탭을 마우스 가운데 버튼으로 클릭하거나 Ctrl+W
- 폴더를 새 탭으로 열기 : 폴더를 가운데 버튼으로 클릭하거나 Ctrl+Enter
- 이름 바꾸기 : F2를 누르면 목록에서 바로 고칩니다. Enter 확정, Esc 취소
- 칸마다 있는 작은 버튼 : 새 폴더 · 붙여넣기 · 이름 바꾸기 · 삭제 · 더 보기
- 목록 거르기 : F3을 누르고 글자를 입력합니다. 띄어 쓴 단어는 모두 들어간 이름만 남깁니다
- 정렬 : 이름 · 형식 · 크기 같은 열 머리글을 클릭합니다. 한 번 더 누르면 반대 순서. 이름 속 숫자는 크기 순(1, 2, 10)
- 보일 열 고르기 : 열 머리글을 오른쪽 클릭합니다
- Windows 탐색기로 보기 : 파일이나 폴더를 오른쪽 클릭 → 탐색기에서 열기 / 탐색기에서 위치 열기
- 바로가기 : 폴더 · 문서 바로가기만 두 번 클릭으로 엽니다. 프로그램 바로가기는 보안상 탐색기에서 여세요
- 즐겨찾기 버튼 : 현재 폴더 추가 · 삭제, Windows 바로 가기(빠른 액세스), 드라이브
- 삭제 : 지운 파일은 휴지통으로 갑니다

# 찾기
- 하위 검색 (Ctrl+Shift+F) : 위쪽 검색칸에 입력한 말을 현재 폴더와 그 아래 폴더에서 찾습니다
- 색인 (Ctrl+F) : FindAll 창이 만들어 둔 색인에서 빠르게 찾습니다
- FindAll 창 (F4) : 조건을 자세히 정해 찾고 색인도 만드는 별도 창을 엽니다 (네칸 파일 안에 함께 들어 있음)
- 색인이 아직 없으면 : F4로 FindAll 창을 열어 두면 드라이브 색인을 배경에서 만듭니다. 다 될 때까지 창은 최소화해 두세요
- 색인을 늘 새것으로 : 보기 → 'FindAll 창을 네칸과 함께 열기'를 켜면 네칸을 켤 때 FindAll이 최소화로 함께 열립니다
- 윈도우 검색 (Ctrl+Shift+E) : Windows 탐색기 검색으로 넘깁니다
- 돌아가기 : 검색 결과에서 Esc를 누르면 원래 폴더 목록으로 돌아옵니다

# 단축키
Alt+1 ~ 4  /  F6|칸 고르기  /  다음 칸으로
Ctrl+L  /  Alt+D|주소창으로 가기
Alt+←  /  →  /  ↑|뒤로  /  앞으로  /  상위 폴더
F5|새로 고침
Ctrl+T  /  Ctrl+W|새 탭  /  탭 닫기
Ctrl+Shift+T|이 칸에서 방금 닫은 탭 다시 열기
Ctrl+Tab  /  Ctrl+Shift+Tab|다음 탭  /  이전 탭
Enter  /  Ctrl+Enter|열기  /  새 탭에서 열기
Ctrl+A  /  C  /  X  /  V|전체 선택  /  복사  /  잘라내기  /  붙여넣기
Ctrl+Shift+N|새 폴더
F2  /  Delete|이름 바꾸기  /  삭제(휴지통)
Ctrl+Shift+C|경로 복사
Alt+Enter|속성
Backspace|상위 폴더
F1|이 도움말

# 더 알고 싶을 때
아래 '자세한 도움말' 버튼(또는 이 창에서 F1)을 누르면 기능별 설명서가 브라우저로 열립니다.
설명서는 이 프로그램 안에 들어 있어 따로 받을 파일이 없고, 인터넷 연결도 필요 없습니다.
칸 배치, 폴더 트리, 열과 정렬, 검색, 설정 초기화, 문제 해결을 차례로 설명합니다.
'@

# 내장된 자세한 도움말을 폴더에 풀어 놓고 시작 쪽(index.html) 경로를 돌려준다.
function Export-NKHelp {
    param([string]$Dir)
    if (!$Dir) {
        $Dir = [IO.Path]::Combine([Environment]::GetFolderPath('LocalApplicationData'), 'NeKan', 'help')
    }
    $files = Get-Variable -Name NKHelpFiles -Scope Script -ValueOnly -ErrorAction SilentlyContinue
    if (!$files -or !$files.Contains('index.html')) { throw '이 버전에는 자세한 도움말이 들어 있지 않습니다.' }
    [void][IO.Directory]::CreateDirectory($Dir)
    $utf8 = [Text.UTF8Encoding]::new($false)
    foreach ($name in $files.Keys) {
        $text = ([string]$files[$name]) -replace "`r?`n", "`r`n"
        [IO.File]::WriteAllText([IO.Path]::Combine($Dir, $name), $text, $utf8)
    }
    return [IO.Path]::Combine($Dir, 'index.html')
}

function Open-NKHelpDetail {
    $owner = $script:NKForm
    if ($script:NKHelpForm -and !$script:NKHelpForm.IsDisposed) { $owner = $script:NKHelpForm }
    $path = $null
    $errors = @()
    foreach ($dir in @($null, [IO.Path]::Combine([IO.Path]::GetTempPath(), 'NeKan-help'))) {
        try { $path = Export-NKHelp $dir; break } catch { $errors += $_.Exception.Message }
    }
    if (!$path) {
        [void][Windows.Forms.MessageBox]::Show($owner, "자세한 도움말을 준비하지 못했습니다.`n`n$($errors -join "`n")`n`n빠른 도움말만으로도 기본 기능은 모두 쓸 수 있습니다.", '네칸 · 자세한 도움말', 'OK', 'Warning')
        return
    }
    try { [void][Diagnostics.Process]::Start($path) }
    catch {
        [void][Windows.Forms.MessageBox]::Show($owner, "브라우저로 도움말을 열지 못했습니다.`n$path`n`n이 파일을 직접 두 번 클릭해 열어 주세요.`n`n$($_.Exception.Message)", '네칸 · 자세한 도움말', 'OK', 'Warning')
    }
}

# 바탕 화면에 네칸 바로 가기를 만든다. 만든 .lnk 경로를 돌려준다.
function New-NKDesktopShortcut {
    if (!$script:NKScriptPath) { throw '스크립트 위치를 알 수 없어 바로 가기를 만들 수 없습니다.' }
    if ([IO.Path]::GetExtension($script:NKScriptPath) -ne '.ps1') { throw '파일 확장자가 .ps1이어야 바로 가기를 만들 수 있습니다. 확장자를 바꾼 뒤 다시 실행해 주세요.' }
    $desktop = [Environment]::GetFolderPath('DesktopDirectory')
    if (!$desktop) { throw '바탕 화면 폴더를 찾을 수 없습니다.' }
    $exe = [IO.Path]::Combine([Environment]::GetFolderPath('System'), 'WindowsPowerShell', 'v1.0', 'powershell.exe')
    if (![IO.File]::Exists($exe)) { $exe = [Diagnostics.Process]::GetCurrentProcess().MainModule.FileName }
    $lnk = [IO.Path]::Combine($desktop, '네칸 NeKan.lnk')
    $shell = New-Object -ComObject WScript.Shell
    try {
        $s = $shell.CreateShortcut($lnk)
        $s.TargetPath = $exe
        $s.Arguments = '-NoProfile -STA -ExecutionPolicy Bypass -File "{0}"' -f $script:NKScriptPath
        $s.WorkingDirectory = [IO.Path]::GetDirectoryName($script:NKScriptPath)
        $s.WindowStyle = 7
        $s.Description = '네칸 NeKan · 여러 폴더를 한 창에서 살펴보는 탐색기'
        if ($script:NKIconPath -and [IO.File]::Exists($script:NKIconPath)) { $s.IconLocation = "$($script:NKIconPath),0" }
        $s.Save()
        [void][Runtime.InteropServices.Marshal]::ReleaseComObject($s)
    } finally { [void][Runtime.InteropServices.Marshal]::ReleaseComObject($shell) }
    return $lnk
}

function Add-NKHelpText {
    param($Box, [string]$Text, $Fonts)
    $append = {
        param($s, $font, $color)
        $Box.Select($Box.TextLength, 0)
        $Box.SelectionFont = $font
        $Box.SelectionColor = $color
        $Box.SelectedText = $s
    }
    $black = [Drawing.Color]::Black
    $Box.Clear()
    foreach ($raw in ($Text -split "\r?\n")) {
        $line = $raw.TrimEnd()
        $Box.Select($Box.TextLength, 0)
        $Box.SelectionBullet = $false
        $Box.SelectionIndent = 0
        $Box.SelectionHangingIndent = 0
        if ($line -match '^# (.+)$') {
            $head = $Matches[1]
            if ($Box.TextLength -gt 0) { & $append "`n" $Fonts.Body $black }
            & $append ($head + "`n") $Fonts.Head $script:NKNavy
        } elseif ($line -match '^- (.+)$') {
            $item = $Matches[1]
            $Box.SelectionBullet = $true
            $Box.BulletIndent = 14
            $cut = $item.IndexOf(' : ')
            if ($cut -ge 0) {
                & $append $item.Substring(0, $cut) $Fonts.Bold $black
                & $append ('  ' + $item.Substring($cut + 3) + "`n") $Fonts.Body $black
            } else {
                & $append ($item + "`n") $Fonts.Body $black
            }
        } elseif ($line -match '^\d+\. ') {
            $Box.SelectionIndent = 0
            $Box.SelectionHangingIndent = 18
            & $append ($line + "`n") $Fonts.Body $black
        } elseif ($line.Contains('|')) {
            $cut = $line.IndexOf('|')
            $k = $line.Substring(0, $cut)
            $d = $line.Substring($cut + 1)
            $Box.SelectionTabs = [int[]]@(200)
            $Box.SelectionIndent = 8
            & $append $k $Fonts.Bold $script:NKNavy
            & $append ("`t" + $d + "`n") $Fonts.Body $black
        } elseif (!$line) {
            & $append "`n" $Fonts.Body $black
        } else {
            & $append ($line + "`n") $Fonts.Body $black
        }
    }
    $Box.Select(0, 0)
    $Box.ScrollToCaret()
}

function New-NKHelpForm {
    $fonts = @{
        Body  = [Drawing.Font]::new('맑은 고딕', 10)
        Bold  = [Drawing.Font]::new('맑은 고딕', 10, [Drawing.FontStyle]::Bold)
        Head  = [Drawing.Font]::new('맑은 고딕', 11.5, [Drawing.FontStyle]::Bold)
        Title = [Drawing.Font]::new('맑은 고딕', 13, [Drawing.FontStyle]::Bold)
        Ui    = [Drawing.Font]::new('맑은 고딕', 9)
    }
    $form = [Windows.Forms.Form]::new()
    $form.Text = '네칸 빠른 도움말'
    $form.Font = $fonts.Ui
    $form.Size = [Drawing.Size]::new(680, 700)
    $form.MinimumSize = [Drawing.Size]::new(640, 400)
    $form.ShowInTaskbar = $false
    $form.KeyPreview = $true
    $form.Tag = $fonts
    if ($script:NKForm -and $script:NKForm.Icon) { $form.Icon = $script:NKForm.Icon }

    $form.StartPosition = 'Manual'
    if ($script:NKForm -and !$script:NKForm.IsDisposed -and $script:NKForm.Visible) { $anchor = $script:NKForm.Bounds }
    else { $anchor = [Windows.Forms.Screen]::PrimaryScreen.WorkingArea }
    $area = [Windows.Forms.Screen]::FromRectangle($anchor).WorkingArea
    $w = $form.Width
    $h = $form.Height
    if ($h -gt $area.Height - 40) { $h = $area.Height - 40 }
    if ($w -gt $area.Width) { $w = $area.Width }
    $x = $anchor.X + [int](($anchor.Width - $w) / 2)
    $y = $anchor.Y + [int](($anchor.Height - $h) / 2)
    if ($x + $w -gt $area.Right) { $x = $area.Right - $w }
    if ($y + $h -gt $area.Bottom) { $y = $area.Bottom - $h }
    if ($x -lt $area.Left) { $x = $area.Left }
    if ($y -lt $area.Top) { $y = $area.Top }
    $form.Bounds = [Drawing.Rectangle]::new($x, $y, $w, $h)

    $header = [Windows.Forms.Label]::new()
    $header.Dock = 'Top'
    $header.Height = 56
    $header.BackColor = $script:NKNavy
    $header.ForeColor = [Drawing.Color]::White
    $header.Font = $fonts.Title
    $header.TextAlign = 'MiddleLeft'
    $header.Padding = [Windows.Forms.Padding]::new(16, 0, 0, 0)
    $header.Text = '네칸 빠른 도움말'

    $sub = [Windows.Forms.Label]::new()
    $sub.Dock = 'Top'
    $sub.Height = 30
    $sub.BackColor = $script:NKLight
    $sub.ForeColor = $script:NKNavy
    $sub.TextAlign = 'MiddleLeft'
    $sub.Padding = [Windows.Forms.Padding]::new(16, 0, 0, 0)
    $sub.Text = '읽고 바로 쓰는 요약입니다. 언제든 F1을 누르면 다시 열립니다.'

    $bodyHost = [Windows.Forms.Panel]::new()
    $bodyHost.Dock = 'Fill'
    $bodyHost.BackColor = [Drawing.Color]::White
    $bodyHost.Padding = [Windows.Forms.Padding]::new(18, 12, 8, 6)
    $box = [Windows.Forms.RichTextBox]::new()
    $box.Name = 'HelpBox'
    $box.Dock = 'Fill'
    $box.ReadOnly = $true
    $box.BorderStyle = 'None'
    $box.BackColor = [Drawing.Color]::White
    $box.DetectUrls = $false
    $box.ScrollBars = 'Vertical'
    $box.WordWrap = $true
    $box.TabStop = $false
    $bodyHost.Controls.Add($box)

    $bottom = [Windows.Forms.Panel]::new()
    $bottom.Dock = 'Bottom'
    $bottom.Height = 50
    $bottom.BackColor = $script:NKLight
    $bottom.Padding = [Windows.Forms.Padding]::new(12, 9, 12, 9)
    $tip = [Windows.Forms.ToolTip]::new()
    $fonts.Tip = $tip
    $close = [Windows.Forms.Button]::new()
    $close.Dock = 'Right'
    $close.Width = 80
    $close.Text = '닫기'
    $close.add_Click({ $this.FindForm().Close() })
    $spacer = [Windows.Forms.Panel]::new()
    $spacer.Dock = 'Right'
    $spacer.Width = 8
    $detail = [Windows.Forms.Button]::new()
    $detail.Dock = 'Right'
    $detail.Width = 150
    $detail.Text = '자세한 도움말 (F1)'
    $detail.add_Click({ try { Open-NKHelpDetail } catch { } })
    $tip.SetToolTip($detail, '기능별 설명서 11쪽을 브라우저로 엽니다. (인터넷 연결 불필요)')
    $spacer2 = [Windows.Forms.Panel]::new()
    $spacer2.Dock = 'Right'
    $spacer2.Width = 8
    $shortcut = [Windows.Forms.Button]::new()
    $shortcut.Dock = 'Right'
    $shortcut.Width = 160
    $shortcut.Text = '바탕 화면 바로 가기'
    $shortcut.add_Click({
        $f = $this.FindForm()
        try {
            $lnk = New-NKDesktopShortcut
            [void][Windows.Forms.MessageBox]::Show($f, "바탕 화면에 바로 가기를 만들었습니다.`n$lnk`n`n다음부터는 이 아이콘을 두 번 클릭해 네칸을 실행하세요.`n파일을 다른 곳으로 옮겼다면 다시 만들어 주세요.", '네칸 · 바로 가기', 'OK', 'Information')
        } catch {
            [void][Windows.Forms.MessageBox]::Show($f, $_.Exception.Message, '네칸 · 바로 가기', 'OK', 'Warning')
        }
    })
    $tip.SetToolTip($shortcut, '바탕 화면에 네칸 실행 아이콘을 만듭니다. 파일 위치가 바뀌면 다시 만드세요.')
    $where = [Windows.Forms.Label]::new()
    $where.Dock = 'Fill'
    $where.TextAlign = 'MiddleLeft'
    $where.ForeColor = $script:NKNavy
    $where.Text = '자세한 도움말은 브라우저로 열립니다.'
    $bottom.Controls.Add($where)
    $bottom.Controls.Add($shortcut)
    $bottom.Controls.Add($spacer2)
    $bottom.Controls.Add($detail)
    $bottom.Controls.Add($spacer)
    $bottom.Controls.Add($close)

    $form.Controls.Add($bodyHost)
    $form.Controls.Add($bottom)
    $form.Controls.Add($sub)
    $form.Controls.Add($header)
    $form.CancelButton = $close

    $form.add_KeyDown({
        param($s, $e)
        if ($e.KeyCode -eq 'F1') {
            $e.Handled = $true
            $e.SuppressKeyPress = $true
            try { Open-NKHelpDetail } catch { }
        }
    })
    $form.add_FormClosed({
        try { foreach ($fo in $this.Tag.Values) { $fo.Dispose() } } catch { }
        if ([object]::ReferenceEquals($script:NKHelpForm, $this)) { $script:NKHelpForm = $null }
    })
    Add-NKHelpText $box $script:NKQuickHelp $fonts
    return $form
}

function Show-NKQuickHelp {
    if ($script:NKHelpForm -and !$script:NKHelpForm.IsDisposed) {
        if ($script:NKHelpForm.WindowState -eq 'Minimized') { $script:NKHelpForm.WindowState = 'Normal' }
        $script:NKHelpForm.Activate()
        return
    }
    $script:NKHelpForm = New-NKHelpForm
    $script:NKHelpForm.Show($script:NKForm)
}

# Taskbar.ps1
# 작업 표시줄에서 PowerShell 묶음과 분리해 전용 아이콘으로 보이게 한다.
# 창 아이콘은 Add-Type 없이도 적용되고, 묶음 분리·고정 시 다시 실행·콘솔 숨김은 Add-Type이 허용될 때만 동작한다.
$script:TBSource = @'
using System;
using System.Runtime.InteropServices;
namespace NeKanTaskbar {
    public static class Shell {
        [DllImport("shell32.dll", CharSet = CharSet.Unicode)]
        static extern int SetCurrentProcessExplicitAppUserModelID(string appID);
        [DllImport("shell32.dll")]
        static extern int SHGetPropertyStoreForWindow(IntPtr hwnd, ref Guid riid, [MarshalAs(UnmanagedType.Interface)] out IPropertyStore store);
        [DllImport("kernel32.dll")]
        static extern IntPtr GetConsoleWindow();
        [DllImport("kernel32.dll")]
        static extern uint GetConsoleProcessList(uint[] list, uint count);
        [DllImport("user32.dll")]
        static extern bool ShowWindow(IntPtr hwnd, int cmd);
        [DllImport("user32.dll")]
        static extern bool DestroyIcon(IntPtr hIcon);

        [ComImport, Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
        interface IPropertyStore {
            [PreserveSig] int GetCount(out uint count);
            [PreserveSig] int GetAt(uint index, out PropertyKey key);
            [PreserveSig] int GetValue(ref PropertyKey key, IntPtr value);
            [PreserveSig] int SetValue(ref PropertyKey key, ref PropVariant value);
            [PreserveSig] int Commit();
        }
        [StructLayout(LayoutKind.Sequential, Pack = 4)]
        struct PropertyKey { public Guid Fmtid; public uint Pid; }
        // PROPVARIANT: 16바이트(x86) / 24바이트(x64). 문자열(VT_LPWSTR)과 빈 값(VT_EMPTY)만 쓴다.
        [StructLayout(LayoutKind.Explicit)]
        struct PropVariant {
            [FieldOffset(0)] public ushort Vt;
            [FieldOffset(8)] public IntPtr Ptr;
            [FieldOffset(16)] public IntPtr Pad;
        }
        static readonly Guid AppModel = new Guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3");
        static readonly Guid StoreIid = new Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99");

        public static bool SetProcessId(string id) {
            try { return SetCurrentProcessExplicitAppUserModelID(id) == 0; } catch { return false; }
        }

        // pid 5 = AppUserModel.ID, 2 = RelaunchCommand, 4 = RelaunchDisplayNameResource, 3 = RelaunchIconResource.
        // 값이 null이면 그 속성을 지운다. 창을 닫기 전에 모두 null로 다시 불러 정리한다.
        public static bool SetWindow(IntPtr hwnd, string id, string command, string name, string icon) {
            IPropertyStore store = null;
            try {
                Guid iid = StoreIid;
                if (SHGetPropertyStoreForWindow(hwnd, ref iid, out store) != 0 || store == null) return false;
                bool relaunch = !string.IsNullOrEmpty(command) && !string.IsNullOrEmpty(name);
                Set(store, 5, id);
                Set(store, 2, relaunch ? command : null);
                Set(store, 4, relaunch ? name : null);
                Set(store, 3, relaunch ? icon : null);
                return store.Commit() == 0;
            } catch { return false; }
            finally { if (store != null) Marshal.ReleaseComObject(store); }
        }

        static void Set(IPropertyStore store, uint pid, string value) {
            PropertyKey key = new PropertyKey();
            key.Fmtid = AppModel;
            key.Pid = pid;
            PropVariant v = new PropVariant();
            if (!string.IsNullOrEmpty(value)) { v.Vt = 31; v.Ptr = Marshal.StringToCoTaskMemUni(value); }
            try { store.SetValue(ref key, ref v); }
            finally { if (v.Ptr != IntPtr.Zero) Marshal.FreeCoTaskMem(v.Ptr); }
        }

        // 이 프로세스만 쓰는 콘솔 창(바로 가기로 실행한 경우)만 숨긴다. 터미널에서 실행했다면 손대지 않는다.
        public static bool HideOwnConsole() {
            try {
                IntPtr h = GetConsoleWindow();
                if (h == IntPtr.Zero) return false;
                uint[] list = new uint[4];
                if (GetConsoleProcessList(list, 4) != 1) return false;
                return ShowWindow(h, 0);
            } catch { return false; }
        }

        public static System.Drawing.Icon ToIcon(System.Drawing.Bitmap bmp) {
            IntPtr h = bmp.GetHicon();
            try {
                using (System.Drawing.Icon tmp = System.Drawing.Icon.FromHandle(h)) { return (System.Drawing.Icon)tmp.Clone(); }
            } finally { DestroyIcon(h); }
        }
    }
}
'@

function Initialize-TBShell {
    $known = Get-Variable -Name TBReady -Scope Script -ValueOnly -ErrorAction Ignore
    if ($null -ne $known) { return $known }
    $script:TBReady = $false
    try {
        # ISE 등 다른 프로그램 안에서 실행하면 그 프로그램의 작업 표시줄 묶음을 바꾸지 않는다.
        $name = [Diagnostics.Process]::GetCurrentProcess().ProcessName
        if ($name -ne 'powershell' -and $name -ne 'pwsh') { return $false }
        if (!('NeKanTaskbar.Shell' -as [type])) {
            Add-Type -ReferencedAssemblies System.Drawing -TypeDefinition $script:TBSource -ErrorAction Stop
        }
        $script:TBReady = $true
    } catch { $script:TBReady = $false }
    return $script:TBReady
}

function New-TBIconBitmap([string]$Kind, [int]$Size) {
    $bmp = [Drawing.Bitmap]::new($Size, $Size)
    $g = [Drawing.Graphics]::FromImage($bmp)
    try {
        $g.SmoothingMode = [Drawing.Drawing2D.SmoothingMode]::AntiAlias
        $u = $Size / 16.0
        $r = 3.0 * $u
        $x = 0.5 * $u
        $w = $Size - 1.0 * $u
        $path = [Drawing.Drawing2D.GraphicsPath]::new()
        $path.AddArc([float]$x, [float]$x, [float](2 * $r), [float](2 * $r), 180, 90)
        $path.AddArc([float]($x + $w - 2 * $r), [float]$x, [float](2 * $r), [float](2 * $r), 270, 90)
        $path.AddArc([float]($x + $w - 2 * $r), [float]($x + $w - 2 * $r), [float](2 * $r), [float](2 * $r), 0, 90)
        $path.AddArc([float]$x, [float]($x + $w - 2 * $r), [float](2 * $r), [float](2 * $r), 90, 90)
        $path.CloseFigure()
        $back = if ($Kind -eq 'FindAll') { [Drawing.Color]::FromArgb(31, 94, 168) } else { [Drawing.Color]::FromArgb(24, 47, 72) }
        $brush = [Drawing.SolidBrush]::new($back)
        try { $g.FillPath($brush, $path) } finally { $brush.Dispose(); $path.Dispose() }
        if ($Kind -eq 'FindAll') {
            # 돋보기
            $pen = [Drawing.Pen]::new([Drawing.Color]::White, [float](1.6 * $u))
            try {
                $g.DrawEllipse($pen, [float](3.0 * $u), [float](3.0 * $u), [float](7.0 * $u), [float](7.0 * $u))
                $pen.Width = [float](2.2 * $u)
                $pen.StartCap = [Drawing.Drawing2D.LineCap]::Round
                $pen.EndCap = [Drawing.Drawing2D.LineCap]::Round
                $g.DrawLine($pen, [float](9.3 * $u), [float](9.3 * $u), [float](12.8 * $u), [float](12.8 * $u))
            } finally { $pen.Dispose() }
        } else {
            # 네 칸 창. 왼쪽 위 칸은 활성 칸 색
            $m = 2.5 * $u
            $gap = 1.0 * $u
            $p = ($Size - 2 * $m - $gap) / 2
            foreach ($i in 0..3) {
                $px = $m + ($i % 2) * ($p + $gap)
                $py = $m + [Math]::Floor($i / 2) * ($p + $gap)
                $c = if ($i -eq 0) { [Drawing.Color]::FromArgb(0, 170, 160) } else { [Drawing.Color]::FromArgb(238, 244, 249) }
                $b = [Drawing.SolidBrush]::new($c)
                try { $g.FillRectangle($b, [float]$px, [float]$py, [float]$p, [float]$p) } finally { $b.Dispose() }
            }
        }
    } finally { $g.Dispose() }
    return $bmp
}

# PNG 이미지를 담은 .ico 파일 내용 (Windows Vista 이후 셸이 읽는 형식)
function Get-TBIconBytes([string]$Kind) {
    $sizes = @(16, 24, 32, 48, 256)
    $pngs = @(foreach ($s in $sizes) {
        $bmp = New-TBIconBitmap $Kind $s
        $ms = [IO.MemoryStream]::new()
        try { $bmp.Save($ms, [Drawing.Imaging.ImageFormat]::Png); , $ms.ToArray() } finally { $ms.Dispose(); $bmp.Dispose() }
    })
    $out = [IO.MemoryStream]::new()
    $bw = [IO.BinaryWriter]::new($out)
    try {
        $bw.Write([uint16]0); $bw.Write([uint16]1); $bw.Write([uint16]$sizes.Count)
        $offset = 6 + 16 * $sizes.Count
        for ($i = 0; $i -lt $sizes.Count; $i++) {
            $s = $sizes[$i]
            $len = $pngs[$i].Length
            $bw.Write([byte]($s % 256)); $bw.Write([byte]($s % 256)); $bw.Write([byte]0); $bw.Write([byte]0)
            $bw.Write([uint16]1); $bw.Write([uint16]32); $bw.Write([uint32]$len); $bw.Write([uint32]$offset)
            $offset += $len
        }
        foreach ($png in $pngs) { $bw.Write([byte[]]$png) }
        $bw.Flush()
        return , $out.ToArray()
    } finally { $bw.Dispose() }
}

# 아이콘 파일은 내용이 바뀌었을 때만 다시 쓴다. 쓸 수 없으면 $null (아이콘 없이 진행)
function Save-TBIconFile([string]$Kind, [string]$Path) {
    if ([string]::IsNullOrWhiteSpace($Path)) { return $null }
    try {
        $bytes = Get-TBIconBytes $Kind
        [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($Path))
        if ([IO.File]::Exists($Path)) {
            $old = [IO.File]::ReadAllBytes($Path)
            if ([Convert]::ToBase64String($old) -eq [Convert]::ToBase64String($bytes)) { return $Path }
        }
        [IO.File]::WriteAllBytes($Path, $bytes)
        return $Path
    } catch { return $null }
}

# 바로 가기에서 -File/-Command로 실행했고 -NoExit가 없으면, 창을 닫을 때 프로세스도 끝난다.
function Test-TBOneShot([string]$CommandLine) {
    return ($CommandLine -match '(?i)\s"?-(file|f|command|c)"?\s') -and ($CommandLine -notmatch '(?i)\s"?-noe(xit)?"?(\s|$)')
}

# 창을 띄우기 전에(ShowDialog 전) 부른다.
# Command를 비우면 현재 명령줄(-File/-Command 실행일 때만)을 고정 시 다시 실행 명령으로 쓴다.
function Enable-TBTaskbar($Form, [string]$Id, [string]$Kind, [string]$Name, [string]$IconPath, [string]$Command) {
    $shell = Initialize-TBShell
    try {
        $bmp = New-TBIconBitmap $Kind 32
        try {
            if ($shell) { $Form.Icon = [NeKanTaskbar.Shell]::ToIcon($bmp) }
            else { $Form.Icon = [Drawing.Icon]::FromHandle($bmp.GetHicon()) }
        } finally { $bmp.Dispose() }
    } catch { }
    if (!$shell) { return $false }
    [void][NeKanTaskbar.Shell]::SetProcessId($Id)
    $cmd = [Environment]::CommandLine
    $oneShot = Test-TBOneShot $cmd
    $script:TBWindow = [pscustomobject]@{
        Id = $Id
        Command = $(if ($Command) { $Command } elseif ($cmd -match '(?i)\s"?-(file|f|command|c)"?\s') { $cmd } else { $null })
        Name = $Name
        Icon = $(if ($IconPath) { "$IconPath,0" } else { $null })
        HideConsole = $oneShot
    }
    $Form.add_HandleCreated({
        try { $w = $script:TBWindow; [void][NeKanTaskbar.Shell]::SetWindow($this.Handle, $w.Id, $w.Command, $w.Name, $w.Icon) } catch { }
    })
    $Form.add_Shown({
        try { if ($script:TBWindow.HideConsole) { [void][NeKanTaskbar.Shell]::HideOwnConsole() } } catch { }
    })
    $Form.add_FormClosed({
        try { [void][NeKanTaskbar.Shell]::SetWindow($this.Handle, $null, $null, $null, $null) } catch { }
    })
    if ($Form.IsHandleCreated) {
        $w = $script:TBWindow
        [void][NeKanTaskbar.Shell]::SetWindow($Form.Handle, $w.Id, $w.Command, $w.Name, $w.Icon)
    }
    return $true
}

# Extras.ps1
function Get-NKFavoriteFile {
    $local = [Environment]::GetFolderPath('LocalApplicationData')
    if (!$local) { throw '로컬 앱 데이터 폴더를 찾을 수 없습니다.' }
    Get-NKStateFile ([IO.Path]::Combine($local,'NeKan','favorites.json'))
}

function Get-NKFavorites {
    $file = Get-NKFavoriteFile
    if (![IO.File]::Exists($file)) { return }
    $json = [IO.File]::ReadAllText($file,[Text.UTF8Encoding]::new($false,$true))
    $data = ConvertFrom-Json -InputObject $json -ErrorAction Stop
    if ($data.paths -isnot [array]) { throw '즐겨찾기 형식 오류' }
    $items = [Collections.Generic.List[string]]::new()
    foreach ($value in $data.paths) {
        if ($value -isnot [string]) { throw '즐겨찾기 경로 오류' }
        $path = ConvertTo-NKPath $value
        if ($items -notcontains $path) { $items.Add($path) }
    }
    return $items.ToArray()
}

function Save-NKFavorite {
    param($Path,$Remove)
    $file = Get-NKFavoriteFile
    $Path = ConvertTo-NKPath $Path
    $items = @(Get-NKFavorites | Where-Object { $_ -ne $Path })
    if (!$Remove) { $items += $Path }
    $json = ConvertTo-Json -InputObject @{paths=$items} -ErrorAction Stop
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($file))
    $tmp = "$file.$([guid]::NewGuid()).tmp"
    try {
        [IO.File]::WriteAllText($tmp,$json,[Text.UTF8Encoding]::new($false))
        if ([IO.File]::Exists($file)) {
            [IO.File]::Replace($tmp,$file,"$file.bak")
        } else { [IO.File]::Move($tmp,$file) }
    } finally { [IO.File]::Delete($tmp) }
    if ($Remove) { Set-NKNotice '즐겨찾기에서 삭제했습니다.' }
    else { Set-NKNotice '즐겨찾기에 추가했습니다.' }
}

function Show-NKMultiOpen {
    param($Index)
    $dlg = [Windows.Forms.Form]::new()
    try {
        $dlg.Text = '여러 폴더를 새 탭으로 열기'
        $dlg.Font = $script:NKForm.Font
        $dlg.StartPosition = 'CenterParent'
        $dlg.ClientSize = [Drawing.Size]::new(560,340)
        $dlg.MinimumSize = [Drawing.Size]::new(440,260)
        $label = [Windows.Forms.Label]::new()
        $label.SetBounds(12,12,530,24)
        $label.Text = '한 줄에 전체 경로 하나를 입력하세요.  예) C:\업무  또는  \\서버\공유'
        $box = [Windows.Forms.TextBox]::new()
        $box.Multiline = $true
        $box.AcceptsReturn = $true
        $box.WordWrap = $false
        $box.ScrollBars = 'Both'
        $box.SetBounds(12,40,536,248)
        $box.Anchor = 'Top,Bottom,Left,Right'
        $open = [Windows.Forms.Button]::new()
        $open.Text = '새 탭으로 열기'
        $open.SetBounds(322,298,132,30)
        $open.DialogResult = 'OK'
        $cancel = [Windows.Forms.Button]::new()
        $cancel.Text = '취소'
        $cancel.SetBounds(462,298,86,30)
        $cancel.DialogResult = 'Cancel'
        $open.Anchor = $cancel.Anchor = 'Bottom,Right'
        $dlg.Controls.AddRange(@($label,$box,$open,$cancel))
        $dlg.CancelButton = $cancel
        $dlg.ActiveControl = $box
        while ($dlg.ShowDialog($script:NKForm) -eq 'OK') {
            try {
                $line = 0
                $folders = @(foreach ($entry in $box.Lines) {
                    $line++
                    if ($entry.Trim()) { ConvertTo-NKPath $entry }
                })
                if (!$folders.Count) { throw '경로를 입력하세요.' }
            } catch {
                [void][Windows.Forms.MessageBox]::Show($script:NKForm,"$line 번째 줄  $($_.Exception.Message)",$dlg.Text)
                continue
            }
            foreach ($folder in $folders) { Open-NKTab $Index $folder }
            break
        }
    } finally { $dlg.Dispose() }
}

function Add-NKExtraItem {
    param($Parent,$Text,$Command,$Value,$Context)
    $item = [Windows.Forms.ToolStripMenuItem]::new()
    $item.Text = $Text.Replace('&','&&')
    $item.Tag = @{ Op=$Command; Value=$Value; Context=$Context }
    if ($Command) {
        $item.Add_Click({
            param($sender,$eventArgs)
            $tag = $sender.Tag
            $ctx = $tag.Context
            $idx = $ctx.Index
            $target = $tag.Value
            try {
                switch ($tag.Op) {
                    'Favorite' { Save-NKFavorite $target $ctx.Remove }
                    'Go' { Navigate-NK $idx $target }
                    'Tab' { Open-NKTab $idx $target }
                    'View' { $script:NKViews[$idx].List.View = $target }
                    'NewTab' { Set-NKNewTabMode $target }
                    'Tree' { Set-NKTreeMode $target }
                    'FindAllAtStart' { Set-NKFindAllAtStart (!$script:NKSession.FindAllAtStart) }
                    'Column' { Set-NKColumnVisible $target ($script:NKSession.ColumnHidden -contains $target) }
                    'ColumnReset' { Reset-NKColumns }
                    'Send' {
                        if (!$target) {
                            $picker = [Windows.Forms.FolderBrowserDialog]::new()
                            try {
                                $picker.Description = '대상 폴더 선택'
                                if ($picker.ShowDialog($script:NKForm) -ne 'OK') { return }
                                $target = ConvertTo-NKPath $picker.SelectedPath
                            } finally { $picker.Dispose() }
                        }
                        Invoke-NKAction $ctx.Action $ctx.Paths $target
                    }
                }
            } catch { Set-NKNotice "작업 실패  $($_.Exception.Message)" }
        })
    }
    [void]$Parent.Add($item)
    return $item
}

function Add-NKNewTabItems($Items, $Context) {
    $s = $script:NKSession
    foreach ($mode in 'Current','Home','Desktop','Documents') {
        $item = Add-NKExtraItem $Items $script:NKNewTabLabels[$mode] NewTab $mode $Context
        $item.Checked = $s.NewTab -eq $mode
    }
    $text = if ($s.NewTabPath) { "지정 폴더  $($s.NewTabPath)" } else { '지정 폴더…' }
    $item = Add-NKExtraItem $Items $text NewTab 'Custom' $Context
    $item.Checked = $s.NewTab -eq 'Custom'
    [void](Add-NKExtraItem $Items '다른 폴더 지정…' NewTab 'Pick' $Context)
}

function Add-NKTreeItems($Items, $Context) {
    $modes = [ordered]@{ Off='트리 끄기'; Shared='공통 트리 (맨 왼쪽 · 선택한 칸을 따라감)'; Pane='칸별 트리 (각 칸 왼쪽)' }
    foreach ($mode in $modes.Keys) {
        $item = Add-NKExtraItem $Items $modes[$mode] Tree $mode $Context
        $item.Checked = $script:NKSession.Tree -eq $mode
    }
}

function Add-NKColumnItems($Items, $Context) {
    foreach ($c in $script:NKColumns) {
        $item = Add-NKExtraItem $Items $c.Text Column $c.Key $Context
        $item.Checked = $script:NKSession.ColumnHidden -notcontains $c.Key
        if ($c.Key -eq 'Name') { $item.Enabled = $false }
    }
    [void]$Items.Add([Windows.Forms.ToolStripSeparator]::new())
    [void](Add-NKExtraItem $Items '열 표시 · 너비 기본값으로' ColumnReset $null $Context)
}

function Invoke-NKExtra {
    param($Action,$Index,$Paths)
    if ($Action -eq 'MultiOpen') { Show-NKMultiOpen $Index; return }
    if ($Action -eq 'Help') { Show-NKQuickHelp; return }
    if ($Action -in 'CopyTo','MoveTo' -and !$Paths) {
        Set-NKNotice '먼저 파일이나 폴더를 선택하세요.'
        return
    }
    $ctx = @{ Action=$Action; Index=$Index; Paths=$Paths }
    $menu = [Windows.Forms.ContextMenuStrip]::new()
    $menu.Font = $script:NKForm.Font
    $items = $menu.Items
    try {
        switch ($Action) {
            'Favorites' {
                $pane = $script:NKSession.Panes[$Index]
                $current = $pane.Tabs[$pane.Selected].Path
                $favorites = @()
                try {
                    $favorites = @(Get-NKFavorites)
                    $ctx.Remove = $favorites -contains $current
                    $label = if ($ctx.Remove) { '현재 폴더 즐겨찾기 삭제' } else { '현재 폴더 즐겨찾기 추가' }
                    if (!$script:NKPending.ContainsKey($Index) -and !$script:NKResults.ContainsKey($Index)) {
                        [void](Add-NKExtraItem $items $label Favorite $current $ctx)
                    }
                } catch {
                    $warning = Add-NKExtraItem $items '즐겨찾기를 읽을 수 없습니다.' $null $null $ctx
                    $warning.Enabled = $false
                }
                if ($favorites.Count) {
                    $newTab = Add-NKExtraItem $items '새 탭으로 열기' $null $null $ctx
                    [void]$items.Add([Windows.Forms.ToolStripSeparator]::new())
                    foreach ($path in $favorites) {
                        [void](Add-NKExtraItem $items $path Go $path $ctx)
                        [void](Add-NKExtraItem $newTab.DropDownItems $path Tab $path $ctx)
                    }
                }
                [void]$items.Add([Windows.Forms.ToolStripSeparator]::new())
                $locations = [ordered]@{ DesktopDirectory='바탕 화면'; MyDocuments='문서'; UserProfile='사용자 폴더' }
                foreach ($key in $locations.Keys) {
                    $path = [Environment]::GetFolderPath($key,'DoNotVerify')
                    if ($path) { [void](Add-NKExtraItem $items $locations[$key] Go $path $ctx) }
                }
                if ($script:NKQuickAccess.Count) {
                    $quick = Add-NKExtraItem $items 'Windows 바로 가기' $null $null $ctx
                    foreach ($q in $script:NKQuickAccess) {
                        $qi = Add-NKExtraItem $quick.DropDownItems $q.Name Go $q.Path $ctx
                        $qi.ToolTipText = $q.Path
                    }
                }
                $drives = Add-NKExtraItem $items '드라이브' $null $null $ctx
                foreach ($drive in [Environment]::GetLogicalDrives()) {
                    [void](Add-NKExtraItem $drives.DropDownItems $drive Go $drive $ctx)
                }
            }
            'View' {
                $modes = [ordered]@{ Details='자세히'; List='목록'; SmallIcon='작은 아이콘' }
                foreach ($mode in $modes.Keys) {
                    $item = Add-NKExtraItem $items $modes[$mode] View $mode $ctx
                    $item.Checked = $script:NKViews[$Index].List.View -eq $mode
                }
                [void]$items.Add([Windows.Forms.ToolStripSeparator]::new())
                $sub = Add-NKExtraItem $items '새 탭에 보여줄 폴더' $null $null $ctx
                Add-NKNewTabItems $sub.DropDownItems $ctx
                $sub = Add-NKExtraItem $items '폴더 트리' $null $null $ctx
                Add-NKTreeItems $sub.DropDownItems $ctx
                $sub = Add-NKExtraItem $items '표시할 열' $null $null $ctx
                Add-NKColumnItems $sub.DropDownItems $ctx
                [void]$items.Add([Windows.Forms.ToolStripSeparator]::new())
                $item = Add-NKExtraItem $items 'FindAll 창을 네칸과 함께 열기 (최소화 · 색인 갱신용)' FindAllAtStart $null $ctx
                $item.Checked = [bool]$script:NKSession.FindAllAtStart
            }
            'Tree' { Add-NKTreeItems $items $ctx }
            'Columns' { Add-NKColumnItems $items $ctx }
            'NewTabMenu' {
                [void](Add-NKExtraItem $items '새 탭 열기' Tab (Get-NKNewTabPath $Index) $ctx)
                [void]$items.Add([Windows.Forms.ToolStripSeparator]::new())
                $head = Add-NKExtraItem $items '새 탭에 보여줄 폴더' $null $null $ctx
                $head.Enabled = $false
                Add-NKNewTabItems $items $ctx
            }
            { $_ -in 'CopyTo','MoveTo' } {
                foreach ($i in (Get-NKVisiblePanes)) {
                    if ($i -eq $Index -or $script:NKPending.ContainsKey($i) -or $script:NKResults.ContainsKey($i)) { continue }
                    $pane = $script:NKSession.Panes[$i]
                    $dest = $pane.Tabs[$pane.Selected].Path
                    [void](Add-NKExtraItem $items "패널 $($i+1)    $dest" Send $dest $ctx)
                }
                try { $favorites = @(Get-NKFavorites) } catch {
                    $favorites = @()
                    Set-NKNotice '즐겨찾기를 읽을 수 없습니다.'
                }
                if ($favorites.Count) {
                    $saved = Add-NKExtraItem $items '즐겨찾기' $null $null $ctx
                    foreach ($path in $favorites) {
                        [void](Add-NKExtraItem $saved.DropDownItems $path Send $path $ctx)
                    }
                }
                [void](Add-NKExtraItem $items '다른 폴더 선택…' Send $null $ctx)
            }
            default { $menu.Dispose(); return }
        }
        $menu.Add_Closed({
            param($sender,$eventArgs)
            $script:NKForm.BeginInvoke([Delegate]::CreateDelegate([Action],$sender,'Dispose')) | Out-Null
        })
        $menu.Show([Windows.Forms.Cursor]::Position)
    } catch { $menu.Dispose(); Set-NKNotice $_.Exception.Message }
}

# External.ps1
function ConvertTo-NKSearchComponent {
    param([string]$Text)
    # .NET Framework의 URI 설정과 관계없이 RFC 3986 비예약 문자만 유지한다.
    $result = [Text.StringBuilder]::new()
    foreach ($b in [Text.UTF8Encoding]::new($false,$true).GetBytes($Text)) {
        if ([char]$b -cmatch '^[A-Za-z0-9._~-]$') {
            [void]$result.Append([char]$b)
        } else {
            [void]$result.Append('%').Append($b.ToString('X2'))
        }
    }
    return $result.ToString()
}

function New-NKWindowsSearchUri {
    param([string]$Query,[string]$Folder)
    if ([string]::IsNullOrWhiteSpace($Query) -or $Query -match '[\x00-\x1f]') {
        throw '한 줄로 검색어를 입력하세요.'
    }
    $location = ConvertTo-NKPath $Folder
    $escapedQuery = ConvertTo-NKSearchComponent $Query
    $escapedLocation = ConvertTo-NKSearchComponent $location
    return "search-ms:query=$escapedQuery&crumb=location:$escapedLocation"
}

function Invoke-NKExternalSearch {
    param([string]$Kind,[int]$Index,[string]$Query,[string]$Folder)
    try {
        switch ($Kind) {
            Windows {
                if ([string]::IsNullOrWhiteSpace($Query)) {
                    Set-NKNotice '상단 검색창에 검색어를 입력한 다음 Windows 검색을 누르세요.'
                    [void]$script:NKQuery.Focus()
                    return
                }
                $start = [Diagnostics.ProcessStartInfo]::new()
                $start.FileName = New-NKWindowsSearchUri $Query $Folder
                $start.UseShellExecute = $true
                $process = [Diagnostics.Process]::Start($start)
                if ($process) { $process.Dispose() }
                Set-NKNotice 'Windows 탐색기에 현재 폴더 검색을 요청했습니다.'
            }
            Full { Open-NKFindAll $Query (ConvertTo-NKPath $Folder) }
            default { throw '지원하지 않는 검색 방식입니다.' }
        }
    } catch {
        Set-NKNotice "검색 요청 실패  $($_.Exception.Message)"
    }
}

# FindAllLink.ps1
# FindAll 원본 (줄 맨 앞의 ~ 하나는 포장 표시라서 읽을 때 뗍니다. 이 사이를 고치지 마세요)
$script:NKFindAllSource = @'
# =====================================================================
#  FindAll vF9.4  -  보안 PC용 파일 탐색기 (드라이브 색인 + 우선순위 + 범위 설정 + 드라이브 자동 정리 + 탐색기식 폴더 트리 + 바로가기 따라가기)
#  전문을 복사해 PowerShell ISE 에 붙여넣고 F5 → 창이 뜹니다.
#
#  [vF9.4 추가]  결과 목록에 '만든 날짜' 열을 추가했습니다. (색인에도 만든 날짜를 담습니다)
#    - 이 버전으로 처음 실행하면 옛 형식 색인을 배경에서 한 번 새로 만듭니다. 다 만들기 전까지 색인 결과의 만든 날짜는 비어 있습니다
#    - vF9.3.1 이하 FindAll 은 새 형식 색인을 읽지 못합니다. 여러 PC·버전을 섞어 쓰지 말고 모두 새 버전으로 바꾸세요
#
#  [vF9.3.1 수정]  FindAll 을 두 번 실행해도 앞서 열린 창의 색인 작업을 건드리지 않습니다.
#    - 이미 열려 있으면 드라이브 점검·정리를 하지 않고 그 창만 앞으로 가져옵니다
#
#  [vF9.3 추가]  네칸(NeKan)과 한 몸으로 동작합니다.
#    - 네칸에서 F4(FindAll 창)를 누르면 이 FindAll 이 별도 창으로 뜹니다 (네칸 파일 안에 이 원본이 들어 있음)
#    - 결과 오른쪽 클릭 → '네칸에서 위치 열기' : 실행 중인 네칸의 현재 칸이 그 위치로 이동합니다
#    - FindAll 창은 한 번에 하나만 뜹니다. 이미 떠 있으면 그 창을 앞으로 가져옵니다 (색인 파일을 두 창이 동시에 쓰지 않도록)
#
#  [vF9.2 수정]  탐색기에서 파일 오른쪽 클릭 → 'PowerShell에서 실행'으로 띄워도 뒤의 콘솔 창을 숨깁니다. (전에는 남아 있었고, 닫으면 FindAll도 꺼졌습니다)
#
#  [vF9.1 추가]  작업 표시줄에서 PowerShell 과 따로 묶이고 전용 아이콘(돋보기)으로 보입니다. 바로 가기로 실행하면 뒤의 파란 콘솔 창은 숨깁니다.
#    - ISE 에서 실행하거나 Add-Type 이 막힌 PC 에서는 창 아이콘만 바뀌고 나머지는 예전과 같습니다
#
#  [vF9 추가]  바로가기 따라가기: 체크한 폴더 "바로 안"에 있는 폴더 바로가기(.lnk)가 가리키는 원래 폴더도 함께 찾습니다.
#    - 바로가기를 모아 둔 폴더를 [경로 추가] 로 범위에 등록하고 체크하면, 그 바로가기들의 원래 폴더 전체를 찾습니다
#    - 트리에서도 바로가기가 "↗ 이름" 으로 보이고, (+) 로 원래 폴더 안을 펼쳐 볼 수 있습니다 (하나만 골라 체크 가능)
#    - 원래 폴더가 색인된 드라이브 안에 있으면 그 색인으로 즉시 찾습니다
#    - 파일을 가리키는 바로가기는 건너뛰고, 대상에 접근할 수 없는 바로가기는 "(연결 안 됨)" 으로 표시합니다
#    - 드라이브 루트(W:\ 등)에 놓인 바로가기는 따라가지 않습니다. 끄려면 $global:FFCfg.FollowLinks = $false
#
#  [vF8 추가]  왼쪽 트리를 탐색기처럼: 범위 아래 하위 폴더를 (+) 로 펼쳐, 원하는 폴더만 체크해 찾습니다.
#    - 펼칠 때 그 폴더의 바로 아래 한 단계만 읽습니다 (배경에서 읽으므로 창이 멈추지 않음)
#    - 체크한 곳만 찾습니다: 하위 폴더를 체크하면 상위의 체크는 풀리고, 상위를 체크하면 그 아래 체크는 풀립니다
#    - 하위 폴더는 따로 색인하지 않고 상위 드라이브의 색인을 그대로 씁니다
#    - 마지막 체크 상태는 다음 실행 때 자동으로 되살립니다
#      (폴더를 읽지 않고 체크한 경로만 표시 → "… 나머지 폴더 보기" 를 누르면 그 폴더 전체를 읽어 표시)
#    - 안쪽에 체크된 폴더가 있는 상위 노드는 파란색으로 보입니다
#    - 트리 우클릭: 이 범위만 선택 · 하위 폴더 새로 고침 · 탐색기에서 열기 · 경로 복사 · 이 폴더를 검색 범위로 저장
#    - 트리와 결과 목록 사이 경계선을 끌어 왼쪽 패널 너비를 조절합니다
#
#  [vF7 추가]  실행할 때마다 네트워크 드라이브 연결을 점검해 자동으로 고칩니다.
#    - 범위마다 실제 네트워크 경로(UNC)를 기억 → 드라이브 문자가 바뀌어도 같은 폴더를 따라감
#    - 문자가 바뀐 드라이브: 경로·이름을 새 문자로 고치고, 색인은 다시 만들지 않고 그대로 옮김
#    - 같은 폴더가 다른 문자로 또 연결된 경우: 하나만 남기고 정리 (색인 중복 방지)
#    - vF6 설정(UNC 기록 없음)은 첫 실행 때 "이름 + 색인 속 폴더 구성"으로 어느 드라이브였는지 식별
#
#  [검색어 칸]  파일·폴더 "이름"을 찾습니다.
#    정산 최종        두 단어 모두 포함 (공백 = AND)
#    "정산 최종"      정확히 이 구문
#    정산 OR 최종     둘 중 하나
#    정산 -백업       백업 제외
#
#  [경로 칸]  "어느 폴더 안에서" 찾을지 좁힙니다. (파일명은 보지 않음)
#    사업장A          경로에 사업장A 가 들어간 폴더 안에서만
#    W:\1팀\2024      전체 경로를 넣으면 그 폴더만 탐색
#
#  [검색 범위]  왼쪽 트리. [범위 설정] 표 하나로 드라이브·팀·내 경로를 관리합니다.
#    - 표의 순서 = 색인 우선순위 (위가 먼저)
#    - 이름·그룹은 자유롭게, "색인" 체크로 미리 색인할지 고릅니다
#    - 상위 드라이브가 색인되면 그 아래 팀·경로는 따로 색인하지 않고 같은 색인을 씁니다
#
#  [명령]
#    ffgui                         창 다시 열기
#    ff "정산 최종" W -In 사업장A    콘솔 검색 (범위: all / 드라이브 문자 / 이름 / 그룹 / 경로)
#                                  -Live 실시간만 / -IndexOnly 색인만 / -E xlsx / -Days 30 / -Sort Date
#    ffscope                       범위 목록 / -Add '<경로>' -Name 이름 / -Remove 이름 / -Priority W,X,V,Q
#    ffindex W                     색인 즉시 생성 (-All 전체, -NoWait 배경)
#    ffdiag                        진단
#    ffdrives                      드라이브 연결 점검표 (-Fix 지금 다시 정리)
#    fo 3 / fd 3                  콘솔 결과 열기 / 폴더 열기
# =====================================================================

# ---------------------------------------------------------------------
# 0. 검색 엔진 (C#, 실행 시 1회 컴파일)
# ---------------------------------------------------------------------
$global:FFEngineSrc = @'
using System;
using System.Collections.Generic;
using System.Collections.Concurrent;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;

namespace FindAll7
{
    public static class Util
    {
        public static readonly char Sep = Path.DirectorySeparatorChar;

        public static string Join(string dir, string name)
        {
            if (string.IsNullOrEmpty(dir)) return name;
            if (dir[dir.Length - 1] == Sep) return dir + name;
            return dir + Sep + name;
        }

        // true when child equals parent or lies under it (case-insensitive)
        public static bool IsUnder(string child, string parent)
        {
            if (string.IsNullOrEmpty(child) || string.IsNullOrEmpty(parent)) return false;
            string c = child.TrimEnd(Sep);
            string p = parent.TrimEnd(Sep);
            if (string.Equals(c, p, StringComparison.OrdinalIgnoreCase)) return true;
            return c.Length > p.Length
                && c.StartsWith(p, StringComparison.OrdinalIgnoreCase)
                && c[p.Length] == Sep;
        }

        public static bool IsUnderAny(string child, string[] parents)
        {
            if (parents == null) return false;
            for (int i = 0; i < parents.Length; i++) if (IsUnder(child, parents[i])) return true;
            return false;
        }

        public static bool ExtOk(string name, string[] exts)
        {
            if (exts == null || exts.Length == 0) return true;
            int dot = name.LastIndexOf('.');
            string ext = dot >= 0 ? name.Substring(dot) : "";
            for (int i = 0; i < exts.Length; i++)
                if (string.Equals(ext, exts[i], StringComparison.OrdinalIgnoreCase)) return true;
            return false;
        }

        internal static long ParseLong(string s, int start, int end)
        {
            long v = 0; bool neg = false; int i = start;
            if (i < end && s[i] == '-') { neg = true; i++; }
            for (; i < end; i++)
            {
                char ch = s[i];
                if (ch < '0' || ch > '9') throw new FormatException("bad number");
                v = v * 10 + (ch - '0');
            }
            return neg ? -v : v;
        }
    }

    // query syntax: space = AND, "phrase", OR, -exclude
    public sealed class Query
    {
        public string[] Inc = new string[0];
        public string[] Exc = new string[0];
        public bool Or;

        public bool IsEmpty { get { return Inc.Length == 0 && Exc.Length == 0; } }

        public bool Test(string s)
        {
            if (s == null) return false;
            StringComparison oic = StringComparison.OrdinalIgnoreCase;
            if (Or && Inc.Length > 0)
            {
                bool hit = false;
                for (int i = 0; i < Inc.Length; i++) if (s.IndexOf(Inc[i], oic) >= 0) { hit = true; break; }
                if (!hit) return false;
            }
            else
            {
                for (int i = 0; i < Inc.Length; i++) if (s.IndexOf(Inc[i], oic) < 0) return false;
            }
            for (int i = 0; i < Exc.Length; i++) if (s.IndexOf(Exc[i], oic) >= 0) return false;
            return true;
        }

        public string Describe()
        {
            return "Inc=[" + string.Join("|", Inc) + "] Exc=[" + string.Join("|", Exc) + "] Mode=" + (Or ? "OR" : "AND");
        }

        public static Query Parse(string text)
        {
            Query q = new Query();
            if (string.IsNullOrEmpty(text)) return q;
            List<string> inc = new List<string>();
            List<string> exc = new List<string>();
            foreach (Match m in Regex.Matches(text, "(-?)\"([^\"]*)\"|(\\S+)"))
            {
                bool neg = false; string t;
                if (m.Groups[2].Success)
                {
                    t = m.Groups[2].Value;
                    neg = m.Groups[1].Value == "-";
                }
                else
                {
                    t = m.Groups[3].Value;
                    if (t.Length > 1 && t[0] == '-') { neg = true; t = t.Substring(1); }
                }
                if (t == "OR") { q.Or = true; continue; }
                if (t == "AND") continue;
                if (t.Length == 0) continue;
                if (neg) exc.Add(t); else inc.Add(t);
            }
            q.Inc = inc.ToArray();
            q.Exc = exc.ToArray();
            return q;
        }
    }

    public sealed class Hit
    {
        public string Type { get; set; }
        public string Name { get; set; }
        public double? SizeKB { get; set; }
        public DateTime? Modified { get; set; }
        public DateTime? Created { get; set; }
        public string Path { get; set; }

        public Hit() { }
        public Hit(string type, string name, double? kb, long ticks, string path)
        {
            Type = type; Name = name; SizeKB = kb; Path = path;
            if (ticks > 0) Modified = new DateTime(ticks); else Modified = null;
            Created = null;
        }
        public Hit(string type, string name, double? kb, long ticks, long cticks, string path)
        {
            Type = type; Name = name; SizeKB = kb; Path = path;
            if (ticks > 0) Modified = new DateTime(ticks); else Modified = null;
            if (cticks > 0) Created = new DateTime(cticks); else Created = null;
        }
    }

    public sealed class IndexMeta
    {
        public string Root;
        public long BuiltUtcTicks;
        public long Items, Dirs, Files, Skipped;
        public double Seconds;
        public int Format;

        public DateTime BuiltLocal { get { return new DateTime(BuiltUtcTicks, DateTimeKind.Utc).ToLocalTime(); } }
        public double AgeHours { get { return (DateTime.UtcNow - new DateTime(BuiltUtcTicks, DateTimeKind.Utc)).TotalHours; } }

        public static IndexMeta Read(string file)
        {
            if (string.IsNullOrEmpty(file) || !File.Exists(file)) return null;
            try
            {
                IndexMeta m = new IndexMeta();
                m.Format = 6;
                foreach (string ln in File.ReadAllLines(file, Encoding.UTF8))
                {
                    int eq = ln.IndexOf('=');
                    if (eq <= 0) continue;
                    string k = ln.Substring(0, eq);
                    string v = ln.Substring(eq + 1);
                    CultureInfo ci = CultureInfo.InvariantCulture;
                    switch (k)
                    {
                        case "Root": m.Root = v; break;
                        case "Built": m.BuiltUtcTicks = long.Parse(v, ci); break;
                        case "Items": m.Items = long.Parse(v, ci); break;
                        case "Dirs": m.Dirs = long.Parse(v, ci); break;
                        case "Files": m.Files = long.Parse(v, ci); break;
                        case "Skipped": m.Skipped = long.Parse(v, ci); break;
                        case "Seconds": m.Seconds = double.Parse(v, ci); break;
                        case "Format": m.Format = int.Parse(v, ci); break;
                    }
                }
                if (m.Root == null || m.BuiltUtcTicks <= 0) return null;
                return m;
            }
            catch (Exception) { return null; }
        }

        public void Write(string file)
        {
            CultureInfo ci = CultureInfo.InvariantCulture;
            StringBuilder sb = new StringBuilder();
            sb.Append("Root=").Append(Root).Append('\n');
            sb.Append("Built=").Append(BuiltUtcTicks.ToString(ci)).Append('\n');
            sb.Append("Items=").Append(Items.ToString(ci)).Append('\n');
            sb.Append("Dirs=").Append(Dirs.ToString(ci)).Append('\n');
            sb.Append("Files=").Append(Files.ToString(ci)).Append('\n');
            sb.Append("Skipped=").Append(Skipped.ToString(ci)).Append('\n');
            sb.Append("Seconds=").Append(Seconds.ToString("0.0", ci)).Append('\n');
            sb.Append("Format=").Append(Format.ToString(ci)).Append('\n');
            string tmp = file + ".tmp";
            File.WriteAllText(tmp, sb.ToString(), new UTF8Encoding(false));
            if (File.Exists(file)) File.Delete(file);
            File.Move(tmp, file);
        }
    }

    // folder walker: builds an index (OutFile set) or runs a live search
    public sealed class ScanJob
    {
        public string Tag;
        public string[] Roots = new string[0];
        public string OutFile;
        public string MetaFile;
        public string[] ExcludeNames = new string[0];
        public string[] ExcludePrefixes = new string[0];
        public string[] SkipReparseUnder = new string[0];
        public int Threads = 8;
        public int MaxDepth = 128;
        public bool LowPriority;
        public Query Q = new Query();
        public Query PQ = new Query();
        public string[] Exts = new string[0];
        public string[] Patterns = new string[] { "*" };
        public bool WantFile = true;
        public bool WantDir = true;
        public int Max;
        public long CutTicks;

        public long DirsDone, DirsFound, Files, Items, Skipped, Found;
        public volatile string Current = "";
        public volatile bool Stop;
        public volatile bool Done;
        public volatile bool Completed;
        public volatile bool MaxReached;
        public volatile string Error;
        public readonly ConcurrentQueue<Hit> Results = new ConcurrentQueue<Hit>();
        public DateTime StartedUtc;
        public DateTime EndedUtc;

        readonly object sync = new object();
        readonly object wlock = new object();
        readonly Queue<Work> queue = new Queue<Work>();
        int active;
        int nextId;
        StreamWriter writer;
        Dictionary<string, bool> exNames;

        struct Work
        {
            public string Path; public int Id; public int Depth;
            public Work(string p, int id, int d) { Path = p; Id = id; Depth = d; }
        }

        public bool IndexMode { get { return !string.IsNullOrEmpty(OutFile); } }

        public double Seconds
        {
            get { DateTime e = Done ? EndedUtc : DateTime.UtcNow; return StartedUtc == DateTime.MinValue ? 0 : (e - StartedUtc).TotalSeconds; }
        }

        // server-side wildcard patterns for live search (AND: longest term, OR: all terms, >4 -> *)
        public static string[] MakePatterns(Query q, string[] exts)
        {
            if (q == null || q.Inc.Length == 0) return new string[] { "*" };
            List<string> seeds = new List<string>();
            if (q.Or) seeds.AddRange(q.Inc);
            else
            {
                string best = q.Inc[0];
                for (int i = 1; i < q.Inc.Length; i++) if (q.Inc[i].Length > best.Length) best = q.Inc[i];
                seeds.Add(best);
            }
            List<string> pats = new List<string>();
            foreach (string k in seeds)
            {
                if (k.IndexOf('*') >= 0 || k.IndexOf('?') >= 0) return new string[] { "*" };
                if (exts != null && exts.Length > 0) { foreach (string e in exts) pats.Add("*" + k + "*" + e); }
                else pats.Add("*" + k + "*");
            }
            if (pats.Count > 4) return new string[] { "*" };
            return pats.ToArray();
        }

        public void Start()
        {
            StartedUtc = DateTime.UtcNow;
            if (Q == null) Q = new Query();
            if (PQ == null) PQ = new Query();
            if (Exts == null) Exts = new string[0];
            if (Patterns == null || Patterns.Length == 0) Patterns = new string[] { "*" };
            if (ExcludePrefixes == null) ExcludePrefixes = new string[0];
            if (SkipReparseUnder == null) SkipReparseUnder = new string[0];
            exNames = new Dictionary<string, bool>(StringComparer.OrdinalIgnoreCase);
            if (ExcludeNames != null) foreach (string n in ExcludeNames) if (!string.IsNullOrEmpty(n)) exNames[n.Trim()] = true;
            Thread t = new Thread(Run);
            t.IsBackground = true;
            t.Start();
        }

        public bool Wait(int ms)
        {
            DateTime until = DateTime.UtcNow.AddMilliseconds(ms);
            while (!Done)
            {
                if (ms >= 0 && DateTime.UtcNow > until) return false;
                Thread.Sleep(20);
            }
            return true;
        }

        void Run()
        {
            string tmp = null;
            try
            {
                if (IndexMode)
                {
                    tmp = OutFile + ".tmp";
                    FileStream fs = new FileStream(tmp, FileMode.Create, FileAccess.Write, FileShare.None, 1 << 16);
                    GZipStream gz = new GZipStream(fs, CompressionMode.Compress);
                    writer = new StreamWriter(gz, new UTF8Encoding(false), 1 << 16);
                    writer.Write("#FF7\n");
                }
                int roots = 0;
                foreach (string r0 in Roots)
                {
                    if (string.IsNullOrEmpty(r0)) continue;
                    string r = r0;
                    bool ok = false;
                    try { ok = Directory.Exists(r); } catch (Exception) { ok = false; }
                    if (!ok) { Interlocked.Increment(ref Skipped); continue; }
                    if (IndexMode)
                    {
                        if (roots > 0) break;
                        long tk = 0;
                        long ctk = 0;
                        try { tk = Directory.GetLastWriteTime(r).Ticks; } catch (Exception) { }
                        try { ctk = Directory.GetCreationTime(r).Ticks; } catch (Exception) { }
                        writer.Write("D\t0\t-1\t" + tk.ToString(CultureInfo.InvariantCulture) + "\t" + ctk.ToString(CultureInfo.InvariantCulture) + "\t" + r + "\n");
                    }
                    queue.Enqueue(new Work(r, 0, 0));
                    Interlocked.Increment(ref DirsFound);
                    roots++;
                }
                if (roots == 0) Error = "NO_ROOT";
                else
                {
                    int n = Math.Max(1, Math.Min(64, Threads));
                    Thread[] ts = new Thread[n];
                    for (int i = 0; i < n; i++)
                    {
                        ts[i] = new Thread(Worker);
                        ts[i].IsBackground = true;
                        if (LowPriority) ts[i].Priority = ThreadPriority.BelowNormal;
                        ts[i].Start();
                    }
                    for (int i = 0; i < n; i++) ts[i].Join();
                }
                if (IndexMode)
                {
                    StreamWriter w = writer;
                    writer = null;
                    w.Flush();
                    w.Dispose();
                    if (!Stop && Error == null)
                    {
                        if (File.Exists(OutFile)) File.Delete(OutFile);
                        File.Move(tmp, OutFile);
                        tmp = null;
                        if (!string.IsNullOrEmpty(MetaFile))
                        {
                            IndexMeta m = new IndexMeta();
                            m.Root = Roots[0];
                            m.BuiltUtcTicks = DateTime.UtcNow.Ticks;
                            m.Items = Interlocked.Read(ref Items);
                            m.Dirs = Interlocked.Read(ref DirsDone);
                            m.Files = Interlocked.Read(ref Files);
                            m.Skipped = Interlocked.Read(ref Skipped);
                            m.Seconds = (DateTime.UtcNow - StartedUtc).TotalSeconds;
                            m.Format = 7;
                            m.Write(MetaFile);
                        }
                        Completed = true;
                    }
                }
                else
                {
                    Completed = Error == null && (!Stop || MaxReached);
                }
            }
            catch (Exception ex)
            {
                Error = ex.GetType().Name + ": " + ex.Message;
            }
            finally
            {
                if (writer != null) { try { writer.Dispose(); } catch (Exception) { } writer = null; }
                if (tmp != null) { try { if (File.Exists(tmp)) File.Delete(tmp); } catch (Exception) { } }
                EndedUtc = DateTime.UtcNow;
                Done = true;
            }
        }

        void Enqueue(Work w)
        {
            lock (sync) { queue.Enqueue(w); Monitor.Pulse(sync); }
            Interlocked.Increment(ref DirsFound);
        }

        void Worker()
        {
            StringBuilder sb = IndexMode ? new StringBuilder(1 << 17) : null;
            try
            {
                while (true)
                {
                    Work w = new Work();
                    bool got = false;
                    lock (sync)
                    {
                        while (true)
                        {
                            if (Stop) break;
                            if (queue.Count > 0) { w = queue.Dequeue(); active++; got = true; break; }
                            if (active == 0) break;
                            Monitor.Wait(sync, 100);
                        }
                        if (!got) Monitor.PulseAll(sync);
                    }
                    if (!got) break;
                    try { Process(w, sb); }
                    catch (Exception) { Interlocked.Increment(ref Skipped); }
                    finally
                    {
                        lock (sync)
                        {
                            active--;
                            DirsDone++;
                            if (active == 0 && queue.Count == 0) Monitor.PulseAll(sync);
                        }
                    }
                    if (sb != null && sb.Length >= (1 << 16)) Flush(sb);
                }
            }
            finally
            {
                if (sb != null && sb.Length > 0) Flush(sb);
            }
        }

        void Flush(StringBuilder sb)
        {
            lock (wlock)
            {
                if (writer != null) writer.Write(sb.ToString());
            }
            sb.Length = 0;
        }

        static long TicksOf(FileSystemInfo f)
        {
            try { return f.LastWriteTime.Ticks; } catch (Exception) { return 0; }
        }

        static long CTicksOf(FileSystemInfo f)
        {
            try { return f.CreationTime.Ticks; } catch (Exception) { return 0; }
        }

        bool Excluded(DirectoryInfo sd)
        {
            if (exNames.ContainsKey(sd.Name)) return true;
            string full = sd.FullName;
            if (ExcludePrefixes.Length > 0 && Util.IsUnderAny(full, ExcludePrefixes)) return true;
            if (SkipReparseUnder.Length > 0)
            {
                bool rp = false;
                try { rp = (sd.Attributes & FileAttributes.ReparsePoint) != 0; } catch (Exception) { rp = false; }
                if (rp && Util.IsUnderAny(full, SkipReparseUnder)) return true;
            }
            return false;
        }

        void AddHit(Hit h)
        {
            Results.Enqueue(h);
            long f = Interlocked.Increment(ref Found);
            if (Max > 0 && f >= Max) { MaxReached = true; Stop = true; }
        }

        void Process(Work w, StringBuilder sb)
        {
            Current = w.Path;
            DirectoryInfo di = new DirectoryInfo(w.Path);
            CultureInfo ci = CultureInfo.InvariantCulture;
            if (IndexMode)
            {
                foreach (FileSystemInfo fi in di.EnumerateFileSystemInfos())
                {
                    if (Stop) return;
                    DirectoryInfo sd = fi as DirectoryInfo;
                    if (sd != null)
                    {
                        if (Excluded(sd)) continue;
                        int id = Interlocked.Increment(ref nextId);
                        sb.Append("D\t").Append(id.ToString(ci)).Append('\t').Append(w.Id.ToString(ci)).Append('\t')
                          .Append(TicksOf(sd).ToString(ci)).Append('\t').Append(CTicksOf(sd).ToString(ci)).Append('\t').Append(sd.Name).Append('\n');
                        Interlocked.Increment(ref Items);
                        if (w.Depth < MaxDepth) Enqueue(new Work(sd.FullName, id, w.Depth + 1));
                    }
                    else
                    {
                        FileInfo f = fi as FileInfo;
                        if (f == null) continue;
                        long len = 0;
                        try { len = f.Length; } catch (Exception) { }
                        sb.Append("F\t").Append(w.Id.ToString(ci)).Append('\t').Append(TicksOf(f).ToString(ci)).Append('\t')
                          .Append(len.ToString(ci)).Append('\t').Append(CTicksOf(f).ToString(ci)).Append('\t').Append(f.Name).Append('\n');
                        Interlocked.Increment(ref Items);
                        Interlocked.Increment(ref Files);
                    }
                }
                return;
            }

            // live search: path condition is judged once per folder; subfolders are walked regardless
            bool pathOk = PQ.IsEmpty || PQ.Test(w.Path);
            foreach (DirectoryInfo sd in di.EnumerateDirectories())
            {
                if (Stop) return;
                if (Excluded(sd)) continue;
                if (pathOk && WantDir && Q.Test(sd.Name))
                {
                    long tk = TicksOf(sd);
                    if (CutTicks <= 0 || tk >= CutTicks) AddHit(new Hit("DIR", sd.Name, null, tk, CTicksOf(sd), sd.FullName));
                }
                if (w.Depth < MaxDepth) Enqueue(new Work(sd.FullName, 0, w.Depth + 1));
            }
            if (!WantFile || !pathOk) return;
            Dictionary<string, bool> seen = Patterns.Length > 1 ? new Dictionary<string, bool>(StringComparer.OrdinalIgnoreCase) : null;
            foreach (string pat in Patterns)
            {
                if (Stop) return;
                try
                {
                    foreach (FileInfo f in di.EnumerateFiles(pat))
                    {
                        if (Stop) return;
                        if (seen != null) { if (seen.ContainsKey(f.Name)) continue; seen[f.Name] = true; }
                        if (!Q.Test(f.Name)) continue;
                        if (!Util.ExtOk(f.Name, Exts)) continue;
                        long tk = TicksOf(f);
                        if (CutTicks > 0 && tk < CutTicks) continue;
                        long len = 0;
                        try { len = f.Length; } catch (Exception) { }
                        AddHit(new Hit("FILE", f.Name, Math.Round(len / 1024.0, 1), tk, CTicksOf(f), f.FullName));
                    }
                }
                catch (Exception) { Interlocked.Increment(ref Skipped); }
            }
        }
    }

    // in-memory index: folder path table + item arrays
    public sealed class FFIndex
    {
        public string Root;
        public string[] DirPath;
        public string[] Names;
        public int[] Parent;
        public long[] Ticks;
        public long[] CTicks;  // creation time (0 = unknown)
        public long[] Sizes;   // -1 = folder
        public int Count;
        public int DirCount;

        public static FFIndex Load(string file)
        {
            List<string> names = new List<string>(1 << 16);
            List<int> parent = new List<int>(1 << 16);
            List<long> ticks = new List<long>(1 << 16);
            List<long> cticks = new List<long>(1 << 16);
            List<long> sizes = new List<long>(1 << 16);
            List<int> dParent = new List<int>(1 << 12);
            List<string> dName = new List<string>(1 << 12);
            string root = null;
            using (FileStream fs = new FileStream(file, FileMode.Open, FileAccess.Read, FileShare.Read, 1 << 16))
            using (GZipStream gz = new GZipStream(fs, CompressionMode.Decompress))
            using (StreamReader sr = new StreamReader(gz, new UTF8Encoding(false), false, 1 << 16))
            {
                string ln = sr.ReadLine();
                if (ln == null) throw new InvalidDataException("BAD_HEADER");
                bool ff7;
                if (ln.StartsWith("#FF7")) ff7 = true;
                else if (ln.StartsWith("#FF6")) ff7 = false;
                else throw new InvalidDataException("BAD_HEADER");
                // FF6: D id parent mt name / F parent mt size name
                // FF7: D id parent mt ct name / F parent mt size ct name
                while ((ln = sr.ReadLine()) != null)
                {
                    if (ln.Length < 9) continue;
                    char kind = ln[0];
                    int a = ln.IndexOf('\t', 2); if (a < 0) continue;
                    int b = ln.IndexOf('\t', a + 1); if (b < 0) continue;
                    int c = ln.IndexOf('\t', b + 1); if (c < 0) continue;
                    int e = c;
                    long ct = 0;
                    if (ff7)
                    {
                        e = ln.IndexOf('\t', c + 1); if (e < 0) continue;
                    }
                    if (kind == 'D')
                    {
                        int id = (int)Util.ParseLong(ln, 2, a);
                        int par = (int)Util.ParseLong(ln, a + 1, b);
                        long tk = Util.ParseLong(ln, b + 1, c);
                        if (ff7) ct = Util.ParseLong(ln, c + 1, e);
                        string nm = ln.Substring(e + 1);
                        if (id < 0) continue;
                        while (dParent.Count <= id) { dParent.Add(-2); dName.Add(null); }
                        dParent[id] = par;
                        dName[id] = nm;
                        if (id == 0) { root = nm; continue; }
                        names.Add(nm); parent.Add(par); ticks.Add(tk); cticks.Add(ct); sizes.Add(-1);
                    }
                    else if (kind == 'F')
                    {
                        // F \t parent \t ticks \t size \t [cticks \t] name
                        int par = (int)Util.ParseLong(ln, 2, a);
                        long tk = Util.ParseLong(ln, a + 1, b);
                        long sz = Util.ParseLong(ln, b + 1, c);
                        if (ff7) ct = Util.ParseLong(ln, c + 1, e);
                        string nm = ln.Substring(e + 1);
                        if (nm.Length == 0) continue;
                        names.Add(nm); parent.Add(par); ticks.Add(tk); cticks.Add(ct); sizes.Add(sz < 0 ? 0 : sz);
                    }
                }
            }
            if (root == null) throw new InvalidDataException("NO_ROOT");
            string[] dp = new string[dParent.Count];
            dp[0] = root;
            for (int i = 1; i < dp.Length; i++)
            {
                int p = dParent[i];
                if (p >= 0 && p < i && dp[p] != null && dName[i] != null) dp[i] = Util.Join(dp[p], dName[i]);
            }
            FFIndex ix = new FFIndex();
            ix.Root = root;
            ix.DirPath = dp;
            ix.DirCount = dp.Length;
            ix.Names = names.ToArray();
            ix.Parent = parent.ToArray();
            ix.Ticks = ticks.ToArray();
            ix.CTicks = cticks.ToArray();
            ix.Sizes = sizes.ToArray();
            ix.Count = ix.Names.Length;
            return ix;
        }

        // prefix: limit to items under this path (null/empty = all). pq: condition on the containing folder path
        public int Search(string prefix, Query q, Query pq, string[] exts, bool wantFile, bool wantDir, int max, long cutTicks, List<Hit> output)
        {
            if (string.IsNullOrEmpty(prefix)) prefix = null;
            if (q == null) q = new Query();
            bool usePq = pq != null && !pq.IsEmpty;
            bool[] ok = new bool[DirCount];
            bool any = false;
            for (int d = 0; d < DirCount; d++)
            {
                string p = DirPath[d];
                if (p == null) continue;
                if (prefix != null && !Util.IsUnder(p, prefix)) continue;
                if (usePq && !pq.Test(p)) continue;
                ok[d] = true; any = true;
            }
            if (!any) return 0;
            int added = 0;
            for (int i = 0; i < Count; i++)
            {
                if (max > 0 && output.Count >= max) break;
                int par = Parent[i];
                if (par < 0 || par >= DirCount || !ok[par]) continue;
                bool isDir = Sizes[i] < 0;
                if (isDir ? !wantDir : !wantFile) continue;
                if (cutTicks > 0 && Ticks[i] < cutTicks) continue;
                string nm = Names[i];
                if (!q.Test(nm)) continue;
                if (!isDir && !Util.ExtOk(nm, exts)) continue;
                double? kb = null;
                if (!isDir) kb = Math.Round(Sizes[i] / 1024.0, 1);
                output.Add(new Hit(isDir ? "DIR" : "FILE", nm, kb, Ticks[i], CTicks[i], Util.Join(DirPath[par], nm)));
                added++;
            }
            return added;
        }

        // number of items under prefix
        public int CountUnder(string prefix)
        {
            if (string.IsNullOrEmpty(prefix)) return Count;
            bool[] ok = new bool[DirCount];
            for (int d = 0; d < DirCount; d++) if (DirPath[d] != null && Util.IsUnder(DirPath[d], prefix)) ok[d] = true;
            int n = 0;
            for (int i = 0; i < Count; i++) { int p = Parent[i]; if (p >= 0 && p < DirCount && ok[p]) n++; }
            return n;
        }
    }

    // background index loader
    public sealed class IndexLoad
    {
        public string FilePath;
        public string Tag;
        public volatile bool Done;
        public FFIndex Result;
        public volatile string Error;

        public static IndexLoad Begin(string file, string tag)
        {
            IndexLoad l = new IndexLoad();
            l.FilePath = file;
            l.Tag = tag;
            Thread t = new Thread(l.Run);
            t.IsBackground = true;
            t.Priority = ThreadPriority.BelowNormal;
            t.Start();
            return l;
        }

        void Run()
        {
            try { Result = FFIndex.Load(FilePath); }
            catch (Exception ex) { Error = ex.GetType().Name + ": " + ex.Message; }
            finally { Done = true; }
        }
    }
}
~'@

function Initialize-FFEngine {
    if ('FindAll7.ScanJob' -as [type]) { return $true }
    try {
        Add-Type -TypeDefinition $global:FFEngineSrc -Language CSharp -ErrorAction Stop
        return $true
    }
    catch {
        Write-Warning ('검색 엔진(C#) 준비에 실패했습니다: ' + $_.Exception.Message)
        return $false
    }
}

# ---------------------------------------------------------------------
# 0-1. 트리 도우미 (C#, vF8~): 폴더 한 단계의 하위 폴더와 바로가기(.lnk)를 배경 스레드에서 읽고, 탐색기와 같은 순서로 정렬한다.
#      vF9: 바로가기가 가리키는 실제 폴더를 읽는다 (WScript.Shell → Shell.Application 순, 설치 불필요).
#      검색 엔진과 따로 컴파일하므로 엔진 코드는 vF6 그대로다.
# ---------------------------------------------------------------------
$global:FFTreeSrc = @'
using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Threading;

namespace FindAll9
{
    // one shortcut: Kind 1 = folder, 2 = file, 3 = target missing / unreachable, 0 = no file-system target
    public sealed class LinkItem
    {
        public string Name;     // file name without ".lnk"
        public string File;     // full path of the .lnk
        public string Target;   // resolved target ("" if none)
        public int Kind;
        public long Ticks;      // .lnk write time when resolved
    }

    public sealed class DirList
    {
        [DllImport("shlwapi.dll", CharSet = CharSet.Unicode, ExactSpelling = true)]
        static extern int StrCmpLogicalW(string a, string b);

        static bool _logical = true;

        // explorer-style ordering (2 before 10); falls back to culture compare
        public static int Compare(string a, string b)
        {
            if (a == null) a = "";
            if (b == null) b = "";
            if (_logical)
            {
                try { return StrCmpLogicalW(a, b); }
                catch { _logical = false; }
            }
            return string.Compare(a, b, StringComparison.CurrentCultureIgnoreCase);
        }

        // every file-system call goes through here (kept as one place on purpose)
        static string Fs(string p) { return p; }

        // ------------------------------------------------------------ shortcuts
        static readonly object _lock = new object();
        static readonly Dictionary<string, LinkItem> _lnk = new Dictionary<string, LinkItem>(StringComparer.OrdinalIgnoreCase);
        static readonly Dictionary<string, long> _dirTicks = new Dictionary<string, long>(StringComparer.OrdinalIgnoreCase);
        static readonly Dictionary<string, LinkItem[]> _dirLinks = new Dictionary<string, LinkItem[]>(StringComparer.OrdinalIgnoreCase);
        static readonly Dictionary<string, long> _dirSeen = new Dictionary<string, long>(StringComparer.OrdinalIgnoreCase);
        public static string LastError = "";

        static object Call(object o, string name, BindingFlags how, params object[] args)
        {
            return o.GetType().InvokeMember(name, how, null, o, args);
        }

        static void Free(object o)
        {
            try { if (o != null && Marshal.IsComObject(o)) Marshal.ReleaseComObject(o); } catch { }
        }

        static string ViaWsh(string lnk)
        {
            object sh = null, sc = null;
            try
            {
                Type t = Type.GetTypeFromProgID("WScript.Shell");
                if (t == null) return null;
                sh = Activator.CreateInstance(t);
                sc = Call(sh, "CreateShortcut", BindingFlags.InvokeMethod, lnk);
                return Call(sc, "TargetPath", BindingFlags.GetProperty) as string;
            }
            catch (Exception ex) { LastError = "WScript.Shell: " + ex.Message; return null; }
            finally { Free(sc); Free(sh); }
        }

        static string ViaShell(string lnk)
        {
            object sh = null, fo = null, it = null, ln = null;
            try
            {
                Type t = Type.GetTypeFromProgID("Shell.Application");
                if (t == null) return null;
                sh = Activator.CreateInstance(t);
                fo = Call(sh, "NameSpace", BindingFlags.InvokeMethod, System.IO.Path.GetDirectoryName(lnk));
                if (fo == null) return null;
                it = Call(fo, "ParseName", BindingFlags.InvokeMethod, System.IO.Path.GetFileName(lnk));
                if (it == null) return null;
                ln = Call(it, "GetLink", BindingFlags.GetProperty);
                if (ln == null) return null;
                return Call(ln, "Path", BindingFlags.GetProperty) as string;
            }
            catch (Exception ex) { LastError = "Shell.Application: " + ex.Message; return null; }
            finally { Free(ln); Free(it); Free(fo); Free(sh); }
        }

        static string Target(string lnk)
        {
            string t = ViaWsh(lnk);
            if (string.IsNullOrEmpty(t)) t = ViaShell(lnk);
            return t == null ? "" : t.Trim();
        }

        static int KindOf(string target)
        {
            if (string.IsNullOrEmpty(target)) return 0;
            try
            {
                if (Directory.Exists(Fs(target))) return 1;
                if (File.Exists(Fs(target))) return 2;
            }
            catch { }
            return 3;
        }

        // "...\이름.lnk" -> "이름"
        static string BaseName(string lnk)
        {
            int k = Math.Max(lnk.LastIndexOf('\\'), lnk.LastIndexOf('/'));
            string nm = k >= 0 ? lnk.Substring(k + 1) : lnk;
            if (nm.EndsWith(".lnk", StringComparison.OrdinalIgnoreCase)) nm = nm.Substring(0, nm.Length - 4);
            return nm;
        }

        // One .lnk, cached by its write time. Kind is re-checked only when the .lnk changes or force is set.
        public static LinkItem Resolve(string lnk, bool force)
        {
            long ticks = 0;
            try { ticks = File.GetLastWriteTimeUtc(Fs(lnk)).Ticks; } catch { }
            LinkItem c;
            lock (_lock) { _lnk.TryGetValue(lnk, out c); }
            if (c != null && !force && c.Ticks == ticks) return c;
            LinkItem r = new LinkItem();
            r.File = lnk;
            r.Name = BaseName(lnk);
            r.Ticks = ticks;
            r.Target = (c != null && !force && c.Ticks == ticks) ? c.Target : Target(lnk);
            r.Kind = KindOf(r.Target);
            lock (_lock) { _lnk[lnk] = r; }
            return r;
        }

        // Shortcuts directly inside a folder, cached by the folder's write time (adding or removing a .lnk changes it).
        public static LinkItem[] Links(string folder, bool force)
        {
            if (string.IsNullOrEmpty(folder)) return new LinkItem[0];
            long ticks = -1;
            try { ticks = Directory.GetLastWriteTimeUtc(Fs(folder)).Ticks; } catch { return new LinkItem[0]; }
            LinkItem[] hit = null;
            long seen = 0;
            lock (_lock)
            {
                long t0;
                if (!force && _dirTicks.TryGetValue(folder, out t0) && t0 == ticks)
                {
                    _dirLinks.TryGetValue(folder, out hit);
                    _dirSeen.TryGetValue(folder, out seen);
                }
            }
            if (hit != null)
            {
                // a target that was unreachable is looked at again after a minute (e.g. the server came back)
                if (DateTime.UtcNow.Ticks - seen > TimeSpan.TicksPerMinute)
                {
                    foreach (LinkItem li in hit) { if (li.Kind == 3) li.Kind = KindOf(li.Target); }
                    lock (_lock) { _dirSeen[folder] = DateTime.UtcNow.Ticks; }
                }
                return hit;
            }
            List<LinkItem> list = new List<LinkItem>();
            try
            {
                foreach (string f in Directory.EnumerateFiles(Fs(folder), "*.lnk"))
                {
                    string nm = System.IO.Path.GetFileName(f);
                    if (!nm.EndsWith(".lnk", StringComparison.OrdinalIgnoreCase)) continue;   // "*.lnk" also matches ".lnkx"
                    string full = folder.EndsWith("\\") ? folder + nm : folder + "\\" + nm;
                    list.Add(Resolve(full, force));
                }
            }
            catch (Exception ex) { LastError = ex.GetType().Name + ": " + ex.Message; }
            list.Sort(delegate (LinkItem x, LinkItem y) { return Compare(x.Name, y.Name); });
            LinkItem[] arr = list.ToArray();
            lock (_lock) { _dirTicks[folder] = ticks; _dirLinks[folder] = arr; _dirSeen[folder] = DateTime.UtcNow.Ticks; }
            return arr;
        }

        // Targets of the folder shortcuts directly inside a folder (what a search of that folder also covers).
        public static string[] FolderTargets(string folder)
        {
            List<string> o = new List<string>();
            foreach (LinkItem li in Links(folder, false))
            {
                if (li.Kind == 1 && !o.Contains(li.Target)) o.Add(li.Target);
            }
            return o.ToArray();
        }

        public static void Forget(string folder)
        {
            lock (_lock) { _dirTicks.Remove(folder); _dirLinks.Remove(folder); _dirSeen.Remove(folder); }
        }

        // ------------------------------------------------------------ one folder listing (background)
        public string Path;
        public string[] Skip = new string[0];
        public bool Force;
        public string[] Dirs = new string[0];
        public LinkItem[] LinkList = new LinkItem[0];
        public volatile bool Done;
        public volatile string Error;
        Thread _t;

        public static DirList Begin(string path, string[] skip, bool force)
        {
            DirList l = new DirList();
            l.Path = path;
            l.Force = force;
            if (skip != null) l.Skip = skip;
            l._t = new Thread(l.Run);
            l._t.IsBackground = true;
            try { l._t.SetApartmentState(ApartmentState.STA); } catch { }   // shell COM objects want STA
            l._t.Start();
            return l;
        }

        public bool Wait(int ms)
        {
            if (Done) return true;
            try { return _t.Join(ms) || Done; }
            catch { return Done; }
        }

        void Run()
        {
            try
            {
                List<string> list = new List<string>();
                DirectoryInfo di = new DirectoryInfo(Fs(Path));
                foreach (DirectoryInfo d in di.EnumerateDirectories())
                {
                    string nm = d.Name;
                    bool skip = false;
                    for (int i = 0; i < Skip.Length; i++)
                    {
                        if (string.Equals(nm, Skip[i], StringComparison.OrdinalIgnoreCase)) { skip = true; break; }
                    }
                    if (skip) continue;
                    FileAttributes a = d.Attributes;
                    if ((a & FileAttributes.Hidden) != 0 && (a & FileAttributes.System) != 0) continue;
                    list.Add(nm);
                }
                list.Sort(Compare);
                Dirs = list.ToArray();
                // shortcuts: folders and broken ones are shown, shortcuts to files are not
                List<LinkItem> ls = new List<LinkItem>();
                foreach (LinkItem li in Links(Path, Force)) { if (li.Kind == 1 || li.Kind == 3) ls.Add(li); }
                LinkList = ls.ToArray();
            }
            catch (Exception ex) { Error = ex.GetType().Name + ": " + ex.Message; }
            finally { Done = true; }
        }
    }
}
~'@

function Initialize-FFTreeHelper {
    if ('FindAll9.DirList' -as [type]) { return $true }
    try {
        Add-Type -TypeDefinition $global:FFTreeSrc -Language CSharp -ErrorAction Stop
        return $true
    }
    catch {
        Write-Warning ('트리 도우미(C#) 준비에 실패해, 폴더를 펼칠 때 그 자리에서 읽습니다 (바로가기 따라가기도 꺼짐): ' + $_.Exception.Message)
        return $false
    }
}

# vF9: 드라이브 루트(W:\) 또는 공유 루트(\\서버\공유)인가 — 이런 곳의 바로가기는 따라가지 않는다
function Test-FFRootPath {
    param([string]$p)
    $r = Get-FFRootForm $p
    if ($r -match '^[A-Za-z]:\\?$') { return $true }
    if ($r -match '^\\\\[^\\]+\\[^\\]+\\?$') { return $true }
    return $false
}

# vF9: 검색 대상(범위 Id 또는 폴더 경로) 목록에, 각 폴더 "바로 안"의 폴더 바로가기가 가리키는 폴더를 덧붙인다.
#      바로가기 목록은 폴더의 수정 시각으로 캐시하므로, 바로가기를 넣거나 빼면 다음 검색부터 반영된다.
function Expand-FFLinkTargets {
    param([string[]]$Targets)
    $out = New-Object System.Collections.ArrayList
    foreach ($t in @($Targets)) { if ($t -and -not $out.Contains([string]$t)) { [void]$out.Add([string]$t) } }
    if (-not $global:FFCfg.FollowLinks -or -not ('FindAll9.DirList' -as [type])) { return $out.ToArray() }
    foreach ($t in @($out.ToArray())) {
        $p = [string]$t
        $sc = Get-FFScope $p
        if ($sc) { $p = [string]$sc.Path }
        if (-not $p -or (Test-FFRootPath $p)) { continue }
        $p = Get-FFRootForm $p
        $hits = @()
        try { $hits = @([FindAll9.DirList]::FolderTargets($p)) } catch { continue }
        foreach ($x in $hits) {
            $x = Get-FFRootForm ([string]$x)
            if ($x -and -not $out.Contains($x)) { [void]$out.Add($x) }
        }
    }
    return $out.ToArray()      # 호출하는 쪽은 @( ) 로 받는다
}

# ---------------------------------------------------------------------
# 1. 설정 (범위 설정 창에서 바꾼 값이 저장되어 이 기본값을 덮어씁니다)
# ---------------------------------------------------------------------
$global:FFCfg = @{
    DataDir      = $null
    RefreshHours = 4        # 색인 자동 갱신 주기(시간). 0 = 자동 갱신 안 함 (없는 색인만 생성)
    Threads      = 12       # 실시간 검색 스레드
    BgThreads    = 8        # 색인 생성 스레드 (색인 작업 1건당)
    IndexJobs    = 1        # 동시에 돌리는 색인 작업 수 (1 = 우선순위대로 하나씩)
    Exclude      = @('$RECYCLE.BIN', 'System Volume Information', '.git', '.svn', '~snapshot', '.snapshot')
    StartupIndex = $true    # 실행 시 없거나 오래된 색인을 우선순위대로 배경 생성
    DetectHours  = 24       # 경로를 못 찾은 "패턴 범위"를 다시 찾는 간격(시간)
    FollowLinks  = $true    # vF9: 체크한 폴더 바로 안의 폴더 바로가기(.lnk) 대상도 함께 검색
}

# 첫 실행 시 드라이브 색인 우선순위 (나머지 네트워크 드라이브 → 로컬 드라이브 순으로 뒤에 붙음)
#   W 부동산금융부 / X 부동산개발금융부 / V 글로벌IB금융부 / Q 투자금융부
$global:FFDefaultOrder = @('W', 'X', 'V', 'Q')

# 기본 팀 범위 (폴더 이름 패턴으로 경로 자동 탐지 — 범위 설정 창에서 수정·추가 가능)
$global:FFDefaultTeams = @(
    @{ Alias = 're1';  Name = '1팀';     Group = '부동산금융';     Pattern = '*부동산금융팀*1팀*' }
    @{ Alias = 're2';  Name = '2팀';     Group = '부동산금융';     Pattern = '*부동산금융팀*2팀*' }
    @{ Alias = 're3';  Name = '3팀';     Group = '부동산금융';     Pattern = '*부동산금융팀*3팀*' }
    @{ Alias = 're4';  Name = '4팀';     Group = '부동산금융';     Pattern = '*부동산금융팀*4팀*' }
    @{ Alias = 'dev1'; Name = '개발1팀'; Group = '부동산개발금융'; Pattern = '*개발금융1팀*' }
    @{ Alias = 'dev2'; Name = '개발2팀'; Group = '부동산개발금융'; Pattern = '*개발금융2팀*' }
)

# 로컬 디스크(C: 등)를 색인할 때 건너뛰는 시스템 폴더
$global:FFLocalSkip = @('Windows', 'Windows.old', 'Program Files', 'Program Files (x86)', 'ProgramData', 'Recovery',
    'PerfLogs', 'MSOCache', 'Intel', 'Config.Msi', '$WinREAgent', '$Windows.~BT', '$Windows.~WS', '$SysReset')
$global:FFLocalSkipNames = @('AppData')

$global:FFScopes = New-Object System.Collections.ArrayList      # 범위 목록 (순서 = 우선순위)
$global:FFIgnoreDrives = New-Object System.Collections.ArrayList # 사용자가 목록에서 뺀 드라이브 문자
$global:FFLastDetect = [datetime]::MinValue
$global:FFRt = @{
    Jobs     = (New-Object System.Collections.ArrayList)   # 진행 중인 색인 작업
    Pend     = (New-Object System.Collections.ArrayList)   # 색인 대기열 (범위 Id, 우선순위 순)
    Idx      = @{}   # Id -> 메모리에 올린 색인
    IdxStamp = @{}   # Id -> 올린 색인의 생성 시각
    Loads    = @{}   # Id -> 불러오는 중인 작업
    LoadStamp = @{}
    Want     = @{}   # 창에서 선택된 적 있는 색인 (완료 시 자동으로 다시 올림)
    Meta     = @{}   # Id -> 색인 요약 캐시
    PathOk   = @{}   # 경로 접근 가능 여부 캐시
    Canon    = @{}   # 경로 정규화 캐시
    Unc      = @{}   # 드라이브 문자 -> UNC
    Msgs     = (New-Object System.Collections.ArrayList)
    DriveReport = @()   # 실행 시 드라이브 자동 정리 내역 (창이 뜰 때 한 번 알림)
}

function Get-FFDataDir {
    if ($global:FFCfg.DataDir) { return $global:FFCfg.DataDir }
    $cands = @()
    if ($env:LOCALAPPDATA) { $cands += (Join-Path $env:LOCALAPPDATA 'findall') }
    $docs = [Environment]::GetFolderPath('MyDocuments')
    if ($docs) { $cands += (Join-Path $docs 'findall') }
    if ($env:TEMP) { $cands += (Join-Path $env:TEMP 'findall') }
    foreach ($c in $cands) {
        try {
            if (-not (Test-Path -LiteralPath $c)) { New-Item -ItemType Directory -Path $c -Force -ErrorAction Stop | Out-Null }
            $probe = Join-Path $c 'write.test'
            Set-Content -LiteralPath $probe -Value 'x' -ErrorAction Stop
            Remove-Item -LiteralPath $probe -Force -ErrorAction SilentlyContinue
            New-Item -ItemType Directory -Path (Join-Path $c 'idx6') -Force -ErrorAction Stop | Out-Null
            $global:FFCfg.DataDir = $c
            return $c
        }
        catch { }
    }
    Write-Warning '쓰기 가능한 저장 폴더를 찾지 못해 색인 기능이 비활성화됩니다.'
    return $null
}

# ---------------------------------------------------------------------
# 2. 공용 도구
# ---------------------------------------------------------------------
# JSON 등에서 들어온 값이 배열이어도 항상 단일 문자열로 만든다.
function ConvertTo-FFText {
    param($v)
    if ($null -eq $v) { return '' }
    if ($v -is [string]) { return $v }
    $first = @($v)[0]
    if ($null -eq $first) { return '' }
    return [string]$first
}

function Format-FFNum {
    param([double]$n)
    if ($n -ge 10000) { return ('{0:0.#}만' -f ($n / 10000)) }
    return ('{0:N0}' -f $n)
}

function Format-FFAge {
    param([double]$h)
    if ($h -lt (1.0 / 60)) { return '방금' }
    if ($h -lt 1) { return ('{0:N0}분' -f ($h * 60)) }
    if ($h -lt 48) { return ('{0:N0}시간' -f $h) }
    return ('{0:N0}일' -f ($h / 24))
}

function Format-FFSec {
    param([double]$s)
    if ($s -lt 60) { return ('{0:N1}초' -f $s) }
    return ('{0}분 {1}초' -f [int][Math]::Floor($s / 60), [int][Math]::Floor($s % 60))
}

# 드라이브 루트는 'W:\', 그 외 경로는 끝의 \ 를 뗀 형태로 맞춘다.
function Get-FFRootForm {
    param([string]$p)
    if (-not $p) { return '' }
    $p = $p.Trim().Trim('"').Trim()
    if (-not $p) { return '' }
    if ($p -match '^[A-Za-z]:\\?$') { return ($p.Substring(0, 1).ToUpper() + ':\') }
    if ($p -match '^[A-Za-z]:\\') { $p = $p.Substring(0, 1).ToUpper() + $p.Substring(1) }
    return $p.TrimEnd('\')
}

# 비교용 정규 경로: 네트워크 드라이브 문자는 UNC 로 바꿔, 같은 폴더를 다른 표기로 넣어도 같다고 판정한다.
function Get-FFCanon {
    param([string]$p)
    if (-not $p) { return '' }
    if ($global:FFRt.Canon.ContainsKey($p)) { return $global:FFRt.Canon[$p] }
    $r = Get-FFRootForm $p
    $out = $r.TrimEnd('\')
    if ($r -match '^([A-Za-z]):') {
        $L = $r.Substring(0, 1).ToUpper()
        if (-not $global:FFRt.Unc.ContainsKey($L)) {
            [void](Get-FFDriveMap)                       # 드라이브 문자 -> UNC 표를 한 번에 채운다
            if (-not $global:FFRt.Unc.ContainsKey($L)) { $global:FFRt.Unc[$L] = '' }
        }
        $u = $global:FFRt.Unc[$L]
        if ($u) { $out = ($u + $r.Substring(2)).TrimEnd('\') }
    }
    $global:FFRt.Canon[$p] = $out
    return $out
}

# vF5 가 저장한 UNC 경로를 가능하면 드라이브 문자 형태로 되돌린다.
function Convert-FFFromUnc {
    param([string]$p)
    if (-not $p -or -not $p.StartsWith('\\')) { return $p }
    foreach ($d in @(Get-PSDrive -PSProvider FileSystem -ErrorAction SilentlyContinue)) {
        $r = [string]$d.DisplayRoot
        if (-not $r -or -not $r.StartsWith('\\')) { continue }
        $r = $r.TrimEnd('\')
        if ($p.TrimEnd('\').Equals($r, [StringComparison]::OrdinalIgnoreCase)) { return ($d.Name.ToUpper() + ':\') }
        if ($p.StartsWith($r + '\', [StringComparison]::OrdinalIgnoreCase)) { return ($d.Name.ToUpper() + ':' + $p.Substring($r.Length).TrimEnd('\')) }
    }
    return $p
}

# Path 를 Owner 범위 색인 안의 표기(색인 루트 기준)로 바꾼다.
function Convert-FFToOwner {
    param([string]$Path, [string]$OwnerPath)
    $c = Get-FFCanon $Path
    $o = Get-FFCanon $OwnerPath
    $base = Get-FFRootForm $OwnerPath
    if ($c.Length -le $o.Length) { return $base }
    $rest = $c.Substring($o.Length).TrimStart('\')
    return [FindAll7.Util]::Join($base, $rest)
}

function Test-FFLocal {
    param([string]$p)
    if ($p -notmatch '^[A-Za-z]:') { return $false }
    try {
        $di = New-Object System.IO.DriveInfo ($p.Substring(0, 1) + ':\')
        return ([string]$di.DriveType -eq 'Fixed')
    }
    catch { return $false }
}

# ---------------------------------------------------------------------
# 3. 검색 범위 (드라이브 · 팀 · 내 경로를 하나의 목록으로)
#    범위 = @{ Id; Name(표시 이름); Group(트리 그룹); Path; Index(색인 여부); Show(트리 표시); Pattern(자동탐지); Alias(콘솔 별칭);
#             Unc(vF7: 이 범위가 가리키는 실제 네트워크 경로. 드라이브 문자가 바뀌어도 이것으로 같은 폴더를 찾음) }
# ---------------------------------------------------------------------
function New-FFScopeId {
    param($List = $global:FFScopes)
    $used = @{}
    foreach ($s in $List) { $used[[string]$s.Id] = $true }
    $n = 1
    while ($used.ContainsKey('s' + $n)) { $n++ }
    return ('s' + $n)
}

function New-FFScope {
    param([string]$Id = '', [string]$Name = '', [string]$Group = '', [string]$Path = '', [bool]$Index = $false,
        [bool]$Show = $true, [string]$Pattern = '', [string]$Alias = '', [string]$Unc = '')
    if (-not $Id) { $Id = New-FFScopeId }
    if (-not $Group) { $Group = '기타' }
    return @{ Id = $Id; Name = $Name; Group = $Group; Path = (Get-FFRootForm $Path); Index = $Index; Show = $Show; Pattern = $Pattern; Alias = $Alias; Unc = $Unc }
}

function Get-FFScope {
    param([string]$Id)
    if (-not $Id) { return $null }
    foreach ($s in $global:FFScopes) { if ($s.Id -eq $Id) { return $s } }
    return $null
}

function Get-FFName {
    param([string]$Id)
    $s = Get-FFScope $Id
    if ($s) { return [string]$s.Name }
    return $Id
}

function Test-FFPathOk {
    param($s, [switch]$Force)
    if (-not $s -or -not $s.Path) { return $false }
    $p = Get-FFRootForm $s.Path
    $c = $global:FFRt.PathOk[$p]
    if (-not $Force -and $c -and ((Get-Date) - $c.T).TotalMinutes -lt 5) { return $c.Ok }
    $ok = $false
    try { $ok = [System.IO.Directory]::Exists($p) } catch { $ok = $false }
    $global:FFRt.PathOk[$p] = @{ T = (Get-Date); Ok = $ok }
    return $ok
}

# 이 경로를 담당하는 색인 범위: 색인이 켜진 범위 중 이 경로를 품은 가장 바깥 것 (없으면 $null)
function Get-FFOwner {
    param([string]$Path)
    if (-not $Path) { return $null }
    $c = Get-FFCanon $Path
    $best = $null
    $bestLen = [int]::MaxValue
    foreach ($o in $global:FFScopes) {
        if (-not $o.Index -or -not $o.Path) { continue }
        $oc = Get-FFCanon $o.Path
        if ($oc.Length -lt $bestLen -and [FindAll7.Util]::IsUnder($c, $oc)) { $best = $o; $bestLen = $oc.Length }
    }
    return $best
}

# 따로 색인 파일을 갖는 범위인가 (색인 켜짐 + 더 바깥의 색인 범위가 없음)
function Test-FFEligible {
    param($s)
    if (-not $s -or -not $s.Index -or -not $s.Path) { return $false }
    $o = Get-FFOwner $s.Path
    return ($o -and $o.Id -eq $s.Id)
}

function Get-FFGroupNames {
    param($List = $global:FFScopes)
    $out = New-Object System.Collections.ArrayList
    foreach ($s in $List) { $g = [string]$s.Group; if ($g -and -not $out.Contains($g)) { [void]$out.Add($g) } }
    return , $out.ToArray()
}

function Get-FFShareName {
    param([string]$L)
    try {
        $d = Get-PSDrive -Name $L -ErrorAction Stop
        $dr = [string]$d.DisplayRoot
        if ($dr) { return $dr.TrimEnd('\').Split('\')[-1] }
    }
    catch { }
    return ''
}

# 내 PC 의 드라이브 목록 (탐색기에 보이는 이름 사용: 예 "투자금융부 (Q:)")
function Get-FFDrives {
    $names = @{}
    try {
        $sh = New-Object -ComObject Shell.Application
        foreach ($it in @($sh.NameSpace(17).Items())) {
            $p = [string]$it.Path
            if ($p -match '^([A-Za-z]):\\?$') { $names[$p.Substring(0, 1).ToUpper()] = [string]$it.Name }
        }
    }
    catch { }
    $out = New-Object System.Collections.ArrayList
    foreach ($di in [System.IO.DriveInfo]::GetDrives()) {
        $t = [string]$di.DriveType
        if ($t -ne 'Fixed' -and $t -ne 'Network') { continue }
        $L = $di.Name.Substring(0, 1).ToUpper()
        $nm = [string]$names[$L]
        if (-not $nm) {
            $lab = ''
            try { if ($di.IsReady) { $lab = [string]$di.VolumeLabel } } catch { }
            if (-not $lab -and $t -eq 'Network') { $lab = Get-FFShareName $L }
            if (-not $lab) { if ($t -eq 'Fixed') { $lab = '로컬 디스크' } else { $lab = '네트워크 드라이브' } }
            $nm = $lab + ' (' + $L + ':)'
        }
        [void]$out.Add(@{ Letter = $L; Root = ($L + ':\'); Name = $nm; Type = $t })
    }
    return , $out.ToArray()
}

# 드라이브 기본 순서: FFDefaultOrder → 나머지 네트워크 → 로컬
function Sort-FFDrives {
    param($Drives)
    $rank = @{}
    foreach ($d in $Drives) {
        $i = [array]::IndexOf($global:FFDefaultOrder, [string]$d.Letter)
        if ($i -lt 0) { if ($d.Type -eq 'Network') { $i = 100 } else { $i = 200 } }
        $rank[[string]$d.Letter] = $i
    }
    return , @($Drives | Sort-Object @{ Expression = { $rank[[string]$_.Letter] } }, @{ Expression = { [string]$_.Letter } })
}

function Get-FFCfgFile {
    $d = Get-FFDataDir
    if (-not $d) { return $null }
    return (Join-Path $d 'scopes6.json')
}

function Save-FFConfig {
    $f = Get-FFCfgFile
    if (-not $f) { return }
    $rows = @()
    foreach ($s in $global:FFScopes) {
        # UNC 기록이 없으면 지금 경로의 실제 네트워크 경로를 기록한다 (드라이브 자동 정리 후에만 저장되므로 안전)
        if (-not $s.Unc -and $s.Path) {
            $cu = Get-FFCanon $s.Path
            if ($cu.StartsWith('\\')) { $s.Unc = $cu }
        }
        $rows += [pscustomobject]@{
            Id = [string]$s.Id; Name = [string]$s.Name; Group = [string]$s.Group; Path = [string]$s.Path
            Index = [bool]$s.Index; Show = [bool]$s.Show; Pattern = [string]$s.Pattern; Alias = [string]$s.Alias
            Unc = [string]$s.Unc
        }
    }
    $o = [pscustomobject]@{
        Version      = 7
        Settings     = [pscustomobject]@{
            RefreshHours = [int]$global:FFCfg.RefreshHours; Threads = [int]$global:FFCfg.Threads
            BgThreads = [int]$global:FFCfg.BgThreads; IndexJobs = [int]$global:FFCfg.IndexJobs
            Exclude = @($global:FFCfg.Exclude); StartupIndex = [bool]$global:FFCfg.StartupIndex
            DetectHours = [int]$global:FFCfg.DetectHours
        }
        IgnoreDrives = @($global:FFIgnoreDrives)
        LastDetect   = $global:FFLastDetect.ToString('o')
        Scopes       = $rows
    }
    try { $o | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $f -Encoding UTF8 }
    catch { Write-Warning "설정 저장 실패: $($_.Exception.Message)" }
}

function Import-FFConfig {
    $f = Get-FFCfgFile
    if (-not $f -or -not (Test-Path -LiteralPath $f)) { return $false }
    try {
        $raw = Get-Content -LiteralPath $f -Raw -Encoding UTF8
        $o = ConvertFrom-Json -InputObject $raw
        $st = $o.Settings
        if ($st) {
            foreach ($k in @('RefreshHours', 'Threads', 'BgThreads', 'IndexJobs', 'DetectHours')) {
                if ($null -ne $st.$k) { $global:FFCfg[$k] = [int]$st.$k }
            }
            if ($null -ne $st.StartupIndex) { $global:FFCfg.StartupIndex = [bool]$st.StartupIndex }
            if ($null -ne $st.Exclude) { $global:FFCfg.Exclude = @(@($st.Exclude) | ForEach-Object { [string]$_ } | Where-Object { $_ }) }
        }
        $global:FFIgnoreDrives.Clear()
        foreach ($x in @($o.IgnoreDrives)) { if ($x) { [void]$global:FFIgnoreDrives.Add(([string]$x).ToUpper()) } }
        if ($o.LastDetect -is [datetime]) { $global:FFLastDetect = $o.LastDetect }
        elseif ($o.LastDetect) {
            try { $global:FFLastDetect = [datetime]::Parse([string]$o.LastDetect, [Globalization.CultureInfo]::InvariantCulture, [Globalization.DateTimeStyles]::RoundtripKind) } catch { }
        }
        $global:FFScopes.Clear()
        foreach ($r in @($o.Scopes)) {
            if ($null -eq $r) { continue }
            $id = ConvertTo-FFText $r.Id
            if (-not $id) { continue }
            $show = $true
            if ($null -ne $r.Show) { $show = [bool]$r.Show }
            $s = New-FFScope -Id $id -Name (ConvertTo-FFText $r.Name) -Group (ConvertTo-FFText $r.Group) -Path (ConvertTo-FFText $r.Path) `
                -Index ([bool]$r.Index) -Show $show -Pattern (ConvertTo-FFText $r.Pattern) -Alias (ConvertTo-FFText $r.Alias) `
                -Unc (ConvertTo-FFText $r.Unc)
            if (-not $s.Name) { $s.Name = $id }
            [void]$global:FFScopes.Add($s)
        }
        return ($global:FFScopes.Count -gt 0)
    }
    catch {
        Write-Warning "설정 읽기 실패: $($_.Exception.Message)"
        return $false
    }
}

# vF5 의 팀 경로(map.json)·즐겨찾기(fav.json)를 가져온다.
function Import-FFLegacy {
    $d = Get-FFDataDir
    if (-not $d) { return }
    $mf = Join-Path $d 'map.json'
    if (Test-Path -LiteralPath $mf) {
        try {
            $rows = ConvertFrom-Json -InputObject (Get-Content -LiteralPath $mf -Raw -Encoding UTF8)
            $n = 0
            foreach ($r in @($rows)) {
                $key = ConvertTo-FFText $r.Key
                $p = ConvertTo-FFText $r.Path
                if (-not $key -or -not $p) { continue }
                $pat = ''
                foreach ($t in $global:FFDefaultTeams) { if ($t.Alias -eq $key) { $pat = $t.Pattern } }
                $lbl = ConvertTo-FFText $r.Label
                if (-not $lbl) { $lbl = $key }
                $grp = ConvertTo-FFText $r.Group
                if (-not $grp) { $grp = '팀' }
                [void]$global:FFScopes.Add((New-FFScope -Name $lbl -Group $grp -Path (Convert-FFFromUnc $p) -Pattern $pat -Alias $key))
                $n++
            }
            if ($n -gt 0) { Write-Host ("  vF5 팀 경로 {0}개를 가져왔습니다." -f $n) -ForegroundColor DarkGray }
        }
        catch { }
    }
    $ff = Join-Path $d 'fav.json'
    if (Test-Path -LiteralPath $ff) {
        try {
            $rows = ConvertFrom-Json -InputObject (Get-Content -LiteralPath $ff -Raw -Encoding UTF8)
            $n = 0
            foreach ($r in @($rows)) {
                $p = ConvertTo-FFText $r.Path
                if (-not $p) { continue }
                $lbl = ConvertTo-FFText $r.Label
                if (-not $lbl) { $lbl = [System.IO.Path]::GetFileName($p.TrimEnd('\')) }
                [void]$global:FFScopes.Add((New-FFScope -Name $lbl -Group '내 경로' -Path (Convert-FFFromUnc $p)))
                $n++
            }
            if ($n -gt 0) { Write-Host ("  vF5 즐겨찾기 {0}개를 가져왔습니다." -f $n) -ForegroundColor DarkGray }
        }
        catch { }
    }
}

# 패턴이 있고 경로가 비었거나 사라진 범위를 드라이브 1~2단계 폴더 이름으로 찾아 채운다.
function Find-FFPatternPaths {
    param($List)
    $need = @($List | Where-Object { $_.Pattern -and (-not $_.Path -or -not [System.IO.Directory]::Exists((Get-FFRootForm $_.Path))) })
    if ($need.Count -eq 0) { return 0 }
    $cand = New-Object System.Collections.ArrayList
    foreach ($d in [System.IO.DriveInfo]::GetDrives()) {
        if ([string]$d.DriveType -ne 'Network') { continue }
        $lv1 = @()
        try { $lv1 = @([System.IO.Directory]::EnumerateDirectories($d.Name)) } catch { continue }
        foreach ($x in $lv1) { [void]$cand.Add($x) }
        foreach ($sub in $lv1) {
            try { foreach ($x in [System.IO.Directory]::EnumerateDirectories($sub)) { [void]$cand.Add($x) } } catch { }
        }
    }
    $found = 0
    foreach ($s in $need) {
        foreach ($c in $cand) {
            if ([System.IO.Path]::GetFileName($c) -like $s.Pattern) {
                $s.Path = Get-FFRootForm $c
                $s.Unc = ''    # 저장할 때 새 경로 기준으로 다시 기록
                $found++
                Write-Host ('  [{0}] {1}' -f $s.Name, $s.Path) -ForegroundColor DarkGray
                break
            }
        }
    }
    return $found
}

function Invoke-FFDetect {
    param([switch]$Force)
    $need = @($global:FFScopes | Where-Object { $_.Pattern -and -not (Test-FFPathOk $_) })
    if ($need.Count -eq 0) { return 0 }
    if (-not $Force) {
        $h = ((Get-Date) - $global:FFLastDetect).TotalHours
        if ($global:FFCfg.DetectHours -lt 0 -or $h -lt $global:FFCfg.DetectHours) { return 0 }
    }
    Write-Host ('경로를 못 찾은 범위 {0}개를 폴더 이름 패턴으로 찾는 중...' -f $need.Count) -ForegroundColor Yellow
    $global:FFLastDetect = Get-Date
    $n = Find-FFPatternPaths $global:FFScopes
    $global:FFRt.PathOk.Clear()
    $global:FFRt.Canon.Clear()
    Save-FFConfig
    return $n
}

# 처음 실행: 내 PC 드라이브 전부 + vF5 설정 + 기본 팀 패턴으로 목록을 만든다.
function Initialize-FFConfig {
    Write-Host '처음 실행: 내 PC 드라이브와 기존(vF5) 설정으로 검색 범위를 만듭니다...' -ForegroundColor Yellow
    $global:FFScopes.Clear()
    $seenUnc = @{}
    foreach ($d in (Sort-FFDrives (Get-FFDriveMap))) {
        if ($d.Key -and $seenUnc.ContainsKey($d.Key)) { continue }   # 같은 폴더가 두 문자로 연결된 경우 하나만
        if ($d.Key) { $seenUnc[$d.Key] = $true }
        [void]$global:FFScopes.Add((New-FFScope -Name $d.Name -Group '드라이브' -Path $d.Root -Index $true -Unc $d.Unc))
        Write-Host ('  [드라이브] {0}' -f $d.Name) -ForegroundColor DarkGray
    }
    Import-FFLegacy
    foreach ($t in $global:FFDefaultTeams) {
        $exists = $false
        foreach ($s in $global:FFScopes) { if ($s.Alias -eq $t.Alias) { $exists = $true; break } }
        if (-not $exists) { [void]$global:FFScopes.Add((New-FFScope -Name $t.Name -Group $t.Group -Path '' -Pattern $t.Pattern -Alias $t.Alias)) }
    }
    [void](Invoke-FFDetect -Force)
    Save-FFConfig
}

# 새로 연결된 드라이브를 목록 끝에 추가 (사용자가 뺀 드라이브, 이미 있는 폴더를 다른 문자로 또 연결한 것은 제외)
function Sync-FFDrives {
    $added = @()
    $have = @{}
    foreach ($s in $global:FFScopes) {
        $p = Get-FFRootForm $s.Path
        if ($p) { $have[$p.ToUpper()] = $true }
        if (Test-FFDriveScope $s) {
            $k = Get-FFUncKey ([string]$s.Unc)
            if (-not $k) { $k = Get-FFUncKey (Get-FFCanon $p) }
            if ($k.StartsWith('\\')) { $have[$k] = $true }
        }
    }
    foreach ($d in (Sort-FFDrives (Get-FFDriveMap))) {
        if (Test-FFIgnored $d) { continue }
        if ($have.ContainsKey($d.Root.ToUpper())) { continue }
        if ($d.Key -and $have.ContainsKey($d.Key)) { continue }   # 같은 폴더가 다른 문자로 또 연결됨 -> 추가하지 않음
        [void]$global:FFScopes.Add((New-FFScope -Name $d.Name -Group '드라이브' -Path $d.Root -Index $true -Unc $d.Unc))
        $have[$d.Root.ToUpper()] = $true
        if ($d.Key) { $have[$d.Key] = $true }
        $added += $d.Name
    }
    if ($added.Count -gt 0) {
        Save-FFConfig
        Write-Host ('새 드라이브를 범위에 추가: ' + ($added -join ', ')) -ForegroundColor DarkGray
    }
}

function Add-FFScope {
    param([string]$Path, [string]$Name, [string]$Group = '내 경로', [bool]$Index = $false)
    $p = Get-FFRootForm $Path
    if (-not $p) { return $null }
    if (-not [System.IO.Directory]::Exists($p)) { Write-Warning "경로가 없습니다: $p"; return $null }
    $pc = Get-FFCanon $p
    foreach ($s in $global:FFScopes) {
        if ((Get-FFCanon $s.Path) -eq $pc) {
            if ($Name) { $s.Name = $Name }
            if ($Group) { $s.Group = $Group }
            $s.Show = $true
            Save-FFConfig
            return $s
        }
    }
    if (-not $Name) { $Name = [System.IO.Path]::GetFileName($p.TrimEnd('\')) }
    if (-not $Name) { $Name = $p }
    if (-not $Group) { $Group = '내 경로' }
    $s = New-FFScope -Name $Name -Group $Group -Path $p -Index $Index
    [void]$global:FFScopes.Add($s)
    Save-FFConfig
    return $s
}

function Remove-FFScope {
    param([string]$Id)
    $s = Get-FFScope $Id
    if (-not $s) { return }
    if (Test-FFDriveScope $s) {
        # 네트워크 드라이브는 문자 대신 UNC 로 기억 (문자가 바뀌어도 다시 추가되지 않도록)
        $L = Get-FFIgnoreEntry $s
        if ($L -and -not $global:FFIgnoreDrives.Contains($L)) { [void]$global:FFIgnoreDrives.Add($L) }
    }
    [void]$global:FFScopes.Remove($s)
    Save-FFConfig
    Reset-FFAfterEdit
}

# ---------------------------------------------------------------------
# 3-1. 드라이브 자동 식별 · 정리 (vF7)
#   네트워크 드라이브의 "문자"는 바뀔 수 있지만 실제 네트워크 경로(UNC)는 그대로다.
#   범위마다 UNC 를 기억해 두고, 실행할 때마다 지금 그 UNC 가 어느 문자에 연결됐는지 보고 고친다.
# ---------------------------------------------------------------------

# 비교용 UNC 키: 소문자 + 서버 이름의 도메인 부분 제거 (\\fs01.hana.com\a 와 \\FS01\a 를 같게 본다)
function Get-FFUncKey {
    param([string]$u)
    if (-not $u) { return '' }
    $u = $u.Trim().TrimEnd('\').ToLowerInvariant()
    if (-not $u.StartsWith('\\')) { return $u }
    $parts = $u.Substring(2).Split('\')
    $h = $parts[0]
    $i = $h.IndexOf('.')
    if ($i -gt 0 -and $h -notmatch '^\d+\.\d+\.\d+\.\d+$') { $h = $h.Substring(0, $i) }
    $parts[0] = $h
    return ('\\' + ($parts -join '\'))
}

# 비교용 이름 키: "부동산금융부 (\\fs01) (W:)" -> "부동산금융부". 의미 없는 기본 이름은 빈 값.
function Get-FFLabelKey {
    param([string]$n)
    if (-not $n) { return '' }
    $t = $n -replace '\s*\(([A-Za-z]:|UNC)\)\s*$', ''
    $t = $t -replace '\(\\\\[^)]*\)', ''
    $t = ($t -replace '\s+', '').ToLowerInvariant()
    if ($t -eq '네트워크드라이브' -or $t -eq '로컬디스크') { return '' }
    return $t
}

# 이름이 자동으로 붙은 것인가 ("... (W:)" 형태). 사용자가 직접 바꾼 이름은 건드리지 않는다.
function Test-FFAutoName {
    param([string]$n)
    return ([string]$n -match '\(([A-Za-z]:|UNC)\)\s*$')
}

# 드라이브 범위인가: 드라이브 루트(W:\) 또는 "드라이브" 그룹의 공유 루트(\\서버\공유)
function Test-FFDriveScope {
    param($s)
    if (-not $s) { return $false }
    $p = Get-FFRootForm ([string]$s.Path)
    if ($p -match '^[A-Z]:\\$') { return $true }
    return ($s.Group -eq '드라이브' -and $p -match '^\\\\[^\\]+\\[^\\]+$')
}

# 지금 연결된 드라이브 표: 문자 · 탐색기 이름 · 종류 · UNC · 비교 키. 문자 -> UNC 캐시도 새로 채운다.
function Get-FFDriveMap {
    $unc = @{}
    try {
        foreach ($ld in @(Get-WmiObject -Class Win32_LogicalDisk -Filter 'DriveType=4' -ErrorAction Stop)) {
            $id = [string]$ld.DeviceID
            $pv = [string]$ld.ProviderName
            if ($id.Length -ge 1 -and $pv) { $unc[$id.Substring(0, 1).ToUpper()] = $pv.TrimEnd('\') }
        }
    }
    catch { }
    foreach ($d in @(Get-PSDrive -PSProvider FileSystem -ErrorAction SilentlyContinue)) {
        $L = ([string]$d.Name).ToUpper()
        if ($L.Length -ne 1 -or $unc.ContainsKey($L)) { continue }
        $r = [string]$d.DisplayRoot
        if ($r -and $r.StartsWith('\\')) { $unc[$L] = $r.TrimEnd('\') }
    }
    $out = New-Object System.Collections.ArrayList
    foreach ($d in (Get-FFDrives)) {
        $u = ''
        if ($d.Type -eq 'Network' -and $unc.ContainsKey($d.Letter)) { $u = [string]$unc[$d.Letter] }
        $share = ''
        if ($u) { $share = Get-FFLabelKey ($u.Split('\')[-1]) }
        [void]$out.Add(@{ Letter = $d.Letter; Root = $d.Root; Name = $d.Name; Type = $d.Type; Unc = $u
                Key = (Get-FFUncKey $u); Label = (Get-FFLabelKey $d.Name); Share = $share })
    }
    $global:FFRt.Unc.Clear()
    foreach ($m in $out) { $global:FFRt.Unc[[string]$m.Letter] = [string]$m.Unc }
    $global:FFRt.Canon.Clear()
    return , $out.ToArray()
}

# 목록에서 뺀 드라이브인가 (vF6 의 문자 기록, vF7 의 UNC 기록 모두 인정)
function Test-FFIgnored {
    param($d)
    foreach ($x in $global:FFIgnoreDrives) {
        $x = [string]$x
        if ($x.Length -eq 1 -and $x -eq [string]$d.Letter) { return $true }
        if ($x.StartsWith('\\') -and $d.Key -and (Get-FFUncKey $x) -eq $d.Key) { return $true }
    }
    return $false
}

# 범위를 목록에서 뺄 때 기억할 값: 네트워크는 UNC, 로컬은 문자
function Get-FFIgnoreEntry {
    param($s)
    $u = [string]$s.Unc
    if (-not $u) { $u = Get-FFCanon $s.Path }
    if ($u.StartsWith('\\')) { return $u }
    $p = Get-FFRootForm $s.Path
    if ($p -match '^[A-Z]:\\$') { return $p.Substring(0, 1) }
    return ''
}

# 폴더 바로 아래 폴더 이름 집합 (드라이브 식별용 "지문")
function Get-FFLiveTopDirs {
    param([string]$Root)
    $set = @{}
    try {
        foreach ($x in [System.IO.Directory]::EnumerateDirectories($Root)) {
            $n = [System.IO.Path]::GetFileName($x)
            if (-not $n -or $global:FFCfg.Exclude -contains $n) { continue }
            $set[$n.ToLowerInvariant()] = $true
        }
    }
    catch { }
    return $set
}

# 색인 파일에 기록된 최상위 폴더 이름 집합. 앞부분(최대 8백만 자)만 읽는다. 색인이 없으면 $null.
function Get-FFIdxTopDirs {
    param([string]$Id)
    $xf = Get-FFIdxPath $Id 'ffx'
    if (-not $xf -or -not (Test-Path -LiteralPath $xf)) { return $null }
    $set = @{}
    $fs = $null; $gz = $null; $sr = $null
    try {
        $fs = New-Object System.IO.FileStream($xf, [System.IO.FileMode]::Open, [System.IO.FileAccess]::Read, [System.IO.FileShare]::Read)
        $gz = New-Object System.IO.Compression.GZipStream($fs, [System.IO.Compression.CompressionMode]::Decompress)
        $sr = New-Object System.IO.StreamReader($gz, (New-Object System.Text.UTF8Encoding($false)))
        $buf = [char[]]::new(8388608)
        $n = $sr.ReadBlock($buf, 0, $buf.Length)
        $txt = [string]::new($buf, 0, $n)
        foreach ($m in [regex]::Matches($txt, '(?m)^D\t\d+\t0\t-?\d+\t([^\r\n]+)$')) {
            $set[$m.Groups[1].Value.ToLowerInvariant()] = $true
        }
    }
    catch { return $null }
    finally {
        foreach ($x in @($sr, $gz, $fs)) { if ($x) { try { $x.Dispose() } catch { } } }
    }
    return $set
}

# 두 이름 집합이 얼마나 겹치는가 (0~1)
function Get-FFJaccard {
    param($A, $B)
    if (-not $A -or -not $B -or $A.Count -eq 0 -or $B.Count -eq 0) { return 0.0 }
    $inter = 0
    foreach ($k in $A.Keys) { if ($B.ContainsKey($k)) { $inter++ } }
    $union = $A.Count + $B.Count - $inter
    if ($union -le 0) { return 0.0 }
    return ([double]$inter / $union)
}

# 색인 파일의 루트 표기만 새 경로로 바꾼다 (내용은 그대로 → 다시 색인하지 않아도 됨).
#   색인 파일 형식: 첫 줄 "#FF7", 둘째 줄 "D<tab>0<tab>-1<tab>수정시각<tab>만든시각<tab>루트", 나머지는 루트 기준 상대 정보
#   (옛 "#FF6" 은 만든시각 없이 5필드. 두 형식 모두 루트 경로는 마지막 필드)
function Move-FFIndexRoot {
    param([string]$Id, [string]$NewRoot)
    $xf = Get-FFIdxPath $Id 'ffx'
    $mf = Get-FFIdxPath $Id 'meta'
    if (-not $xf -or -not (Test-Path -LiteralPath $xf)) { return $true }
    $tmp = $xf + '.mv.tmp'
    $enc = New-Object System.Text.UTF8Encoding($false)
    $ok = $false
    $fi = $null; $gi = $null; $fo = $null; $go = $null
    try {
        $fi = [System.IO.File]::OpenRead($xf)
        $gi = New-Object System.IO.Compression.GZipStream($fi, [System.IO.Compression.CompressionMode]::Decompress)
        $head = New-Object System.Collections.Generic.List[byte]
        $nl = 0
        while ($nl -lt 2) {
            $b = $gi.ReadByte()
            if ($b -lt 0) { throw 'EOF' }
            $head.Add([byte]$b)
            if ($b -eq 10) { $nl++ }
            if ($head.Count -gt 70000) { throw 'HEAD' }
        }
        $lines = $enc.GetString($head.ToArray()).Split("`n")
        if (($lines[0] -cne '#FF6' -and $lines[0] -cne '#FF7') -or -not $lines[1].StartsWith("D`t0`t-1`t")) { throw 'FORMAT' }
        $f = $lines[1].Split("`t")
        $f[$f.Length - 1] = $NewRoot
        $hb = $enc.GetBytes($lines[0] + "`n" + ($f -join "`t") + "`n")
        $fo = [System.IO.File]::Create($tmp)
        $go = New-Object System.IO.Compression.GZipStream($fo, [System.IO.Compression.CompressionMode]::Compress)
        $go.Write($hb, 0, $hb.Length)
        $gi.CopyTo($go, 1048576)
        $ok = $true
    }
    catch { $ok = $false }
    finally {
        foreach ($x in @($go, $fo, $gi, $fi)) { if ($x) { try { $x.Dispose() } catch { } } }
    }
    if (-not $ok) {
        if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Force -ErrorAction SilentlyContinue }
        return $false
    }
    try {
        [System.IO.File]::Delete($xf)
        [System.IO.File]::Move($tmp, $xf)
        if ($mf -and (Test-Path -LiteralPath $mf)) {
            $ls = [System.IO.File]::ReadAllText($mf, $enc).Split("`n")
            for ($i = 0; $i -lt $ls.Length; $i++) { if ($ls[$i].StartsWith('Root=')) { $ls[$i] = 'Root=' + $NewRoot } }
            [System.IO.File]::WriteAllText($mf, ($ls -join "`n"), $enc)
        }
    }
    catch { return $false }
    $global:FFRt.Meta.Remove($Id)
    $global:FFRt.Idx.Remove($Id)
    $global:FFRt.IdxStamp.Remove($Id)
    return $true
}

# 범위 경로를 바꾸면서 그 범위의 색인도 같이 옮긴다. 옮기지 못하면 색인을 지워 다시 만들게 한다.
function Move-FFScopePath {
    param($s, [string]$NewPath)
    $ok = Move-FFIndexRoot ([string]$s.Id) $NewPath
    if (-not $ok) { Remove-FFIdxFiles ([string]$s.Id) }
    $s.Path = Get-FFRootForm $NewPath
    return $ok
}

# UNC 경로를 지금 연결된 드라이브 문자 표기로 바꾼다. 맞는 문자가 없으면 UNC 그대로(접근 가능할 때만), 아니면 ''.
#   $Prefer: 같은 폴더가 여러 문자에 연결돼 있으면 이 문자들을 먼저 고른다
function Convert-FFUncToPath {
    param([string]$Unc, $Map, [string[]]$Prefer = @())
    $key = Get-FFUncKey $Unc
    if (-not $key.StartsWith('\\')) { return '' }
    $raw = $Unc.Trim().TrimEnd('\').Substring(2).Split('\')
    $best = $null; $bestN = -1; $bestPref = $false
    foreach ($m in $Map) {
        if (-not $m.Key) { continue }
        if ($key -ne $m.Key -and -not $key.StartsWith($m.Key + '\')) { continue }
        $n = $m.Key.Substring(2).Split('\').Length
        $pref = $Prefer -contains [string]$m.Letter
        if ($n -gt $bestN -or ($n -eq $bestN -and $pref -and -not $bestPref)) { $best = $m; $bestN = $n; $bestPref = $pref }
    }
    if ($best) {
        $rest = ''
        if ($raw.Length -gt $bestN) { $rest = ($raw[$bestN..($raw.Length - 1)] -join '\') }
        if ($rest) { return (Get-FFRootForm ($best.Root + $rest)) }
        return $best.Root
    }
    $u = $Unc.Trim().TrimEnd('\')
    try { if ([System.IO.Directory]::Exists($u)) { return $u } } catch { }
    return ''
}

# 실행 시 드라이브 자동 정리. 바뀐 내역을 문자열 배열로 돌려준다 ($global:FFRt.DriveReport 에도 저장).
function Repair-FFDrives {
    $rep = New-Object System.Collections.ArrayList
    $map = Get-FFDriveMap
    $net = @($map | Where-Object { $_.Type -eq 'Network' -and $_.Key })
    $byLetter = @{}
    foreach ($m in $map) { $byLetter[[string]$m.Letter] = $m }
    $live = @{}
    $letterMap = @{}     # 옛 문자 -> 새 문자(또는 UNC 루트). UNC 기록이 없는 하위 범위를 옮길 때 사용
    $changed = $false

    # ---- 1. 드라이브 범위: 어느 폴더(UNC)인지 확정하고, 지금 연결된 문자로 경로·이름·색인을 맞춘다
    foreach ($s in @($global:FFScopes)) {
        if (-not (Test-FFDriveScope $s)) { continue }
        $p = Get-FFRootForm $s.Path
        $oldL = ''
        if ($p -match '^[A-Z]:\\$') { $oldL = $p.Substring(0, 1) }
        if ($oldL -and (Test-FFLocal $p)) { continue }          # 로컬 디스크는 대상 아님
        $oldName = [string]$s.Name
        $id = ''; $how = ''

        if (([string]$s.Unc).StartsWith('\\')) { $id = [string]$s.Unc }
        elseif ($p.StartsWith('\\')) { $id = $p }
        else {
            # vF6 설정: UNC 기록이 없으므로 이름 + 색인 속 폴더 구성으로 어느 드라이브였는지 찾는다
            $sl = Get-FFLabelKey $oldName
            $idxTop = Get-FFIdxTopDirs ([string]$s.Id)
            $best = $null; $bestScore = 0; $bestWhy = ''
            foreach ($m in $net) {
                $sc = 0; $w = @()
                if ($sl -and ($sl -eq $m.Label -or $sl -eq $m.Share)) { $sc += 100; $w += '이름 일치' }
                elseif ($sl.Length -ge 2 -and $m.Label.Length -ge 2 -and ($m.Label.Contains($sl) -or $sl.Contains($m.Label))) { $sc += 50; $w += '이름 일부 일치' }
                if ($idxTop -and $idxTop.Count -gt 0) {
                    if (-not $live.ContainsKey($m.Letter)) { $live[$m.Letter] = Get-FFLiveTopDirs $m.Root }
                    $jac = Get-FFJaccard $idxTop $live[$m.Letter]
                    $sc += [int](100 * $jac)
                    if ($jac -ge 0.5) { $w += ('폴더 구성 {0:N0}% 일치' -f (100 * $jac)) }
                }
                if ($m.Letter -eq $oldL) { $sc += 10 }
                if ($sc -gt $bestScore) { $best = $m; $bestScore = $sc; $bestWhy = ($w -join ', ') }
            }
            if ($best -and $bestScore -ge 60) { $id = [string]$best.Unc; $how = $bestWhy }
            elseif ($oldL -and $byLetter.ContainsKey($oldL) -and $byLetter[$oldL].Unc) {
                # 식별 근거가 약함: 지금 그 문자에 연결된 드라이브로 본다. 색인 내용이 전혀 다르면 색인만 다시 만든다.
                $id = [string]$byLetter[$oldL].Unc
                if ($idxTop -and $idxTop.Count -ge 3) {
                    if (-not $live.ContainsKey($oldL)) { $live[$oldL] = Get-FFLiveTopDirs $byLetter[$oldL].Root }
                    if ((Get-FFJaccard $idxTop $live[$oldL]) -lt 0.2) {
                        Remove-FFIdxFiles ([string]$s.Id)
                        [void]$rep.Add(('[{0}] 색인 속 폴더가 지금 {1}: 드라이브와 달라 색인을 다시 만듭니다.' -f $oldName, $oldL))
                    }
                }
            }
            else {
                [void]$rep.Add(('[{0}] 어느 드라이브인지 식별하지 못해 그대로 두었습니다. (범위 설정에서 확인)' -f $oldName))
                continue
            }
        }

        # 지금 이 UNC 가 연결된 문자 (같은 폴더가 두 문자에 연결됐으면 원래 문자 → 기본 순서)
        $key = Get-FFUncKey $id
        $cands = @($net | Where-Object { $_.Key -eq $key })
        $newPath = $p; $newName = ''
        if ($cands.Count -gt 0) {
            $pick = $null
            foreach ($c in $cands) { if ($c.Letter -eq $oldL) { $pick = $c } }
            if (-not $pick) { foreach ($c in (Sort-FFDrives $cands)) { $pick = $c; break } }
            $newPath = $pick.Root; $newName = $pick.Name
        }
        elseif ($p -ne (Get-FFRootForm $id)) {
            # 이 폴더는 지금 어떤 문자에도 연결되어 있지 않다
            $curKey = ''
            if ($oldL -and $byLetter.ContainsKey($oldL)) { $curKey = Get-FFUncKey ([string]$byLetter[$oldL].Unc) }
            $reach = $false
            try { $reach = [System.IO.Directory]::Exists($id) } catch { $reach = $false }
            if ($reach -or ($curKey -and $curKey -ne $key)) {
                # 네트워크 경로로 직접 접근 (옛 문자는 이제 다른 폴더라 그대로 두면 엉뚱한 곳을 검색하게 됨)
                $newPath = Get-FFRootForm $id
                $newName = ((($oldName -replace '\s*\(([A-Za-z]:|UNC)\)\s*$', '').Trim()) + ' (UNC)')
                if (-not $reach) { [void]$rep.Add(('[{0}] 지금 연결되어 있지 않아 네트워크 경로로 바꿔 두었습니다 (다시 연결되면 자동 복귀): {1}' -f $oldName, $id)) }
            }
            else {
                [void]$rep.Add(('[{0}] 지금 연결되어 있지 않습니다: {1}' -f $oldName, $id))
            }
        }

        if ($newPath -ne $p) {
            $moved = Move-FFScopePath $s $newPath
            $tail = ''
            if (-not $moved) { $tail = ' · 색인은 다시 만듭니다' }
            if ($how) { $tail = (' · 근거: ' + $how) + $tail }
            [void]$rep.Add(('[{0}] {1} → {2}{3}' -f $oldName, $p, $newPath, $tail))
            $changed = $true
        }
        if ($oldL) {
            if ($newPath -match '^[A-Z]:\\$') { $letterMap[$oldL] = $newPath.Substring(0, 1) } else { $letterMap[$oldL] = $newPath }
        }
        if ($newName -and $newName -ne $oldName -and (Test-FFAutoName $oldName)) {
            $s.Name = $newName
            [void]$rep.Add(('이름 변경: {0} → {1}' -f $oldName, $newName))
            $changed = $true
        }
        if ([string]$s.Unc -ne $id) { $s.Unc = $id; $changed = $true }
    }

    # ---- 2. 같은 폴더를 가리키는 드라이브 범위가 둘 이상이면 하나만 남긴다
    #        남길 것: 색인이 있는 것 → 목록에서 위(우선순위 높은)의 것. 남긴 것은 그 묶음의 가장 높은 순위 자리로.
    $groups = [ordered]@{}
    foreach ($s in @($global:FFScopes)) {
        if (-not (Test-FFDriveScope $s)) { continue }
        $k = Get-FFUncKey ([string]$s.Unc)
        if (-not $k.StartsWith('\\')) { continue }
        if (-not $groups.Contains($k)) { $groups[$k] = New-Object System.Collections.ArrayList }
        [void]$groups[$k].Add($s)
    }
    foreach ($k in @($groups.Keys)) {
        $g = $groups[$k]
        if ($g.Count -lt 2) { continue }
        $keep = $null
        foreach ($s in $g) { if (Get-FFMeta ([string]$s.Id)) { $keep = $s; break } }
        if (-not $keep) { $keep = $g[0] }
        $pos = $global:FFScopes.IndexOf($g[0])
        foreach ($s in @($g)) {
            if ([object]::ReferenceEquals($s, $keep)) { continue }
            $sp = Get-FFRootForm $s.Path
            if ($sp -match '^[A-Z]:\\$') {
                $kp = Get-FFRootForm $keep.Path
                if ($kp -match '^[A-Z]:\\$') { $letterMap[$sp.Substring(0, 1)] = $kp.Substring(0, 1) } else { $letterMap[$sp.Substring(0, 1)] = $kp }
            }
            [void]$global:FFScopes.Remove($s)
            Remove-FFIdxFiles ([string]$s.Id)
            [void]$rep.Add(('중복 정리: [{0}] 는 [{1}] 과 같은 폴더({2})라 목록에서 뺐습니다.' -f $s.Name, $keep.Name, $keep.Unc))
            $changed = $true
        }
        if (-not [object]::ReferenceEquals($keep, $g[0])) {
            [void]$global:FFScopes.Remove($keep)
            $global:FFScopes.Insert([Math]::Min([Math]::Max(0, $pos), $global:FFScopes.Count), $keep)
        }
    }

    # 이름은 같은데 네트워크 경로가 다른 드라이브 (DFS 경로와 서버 경로처럼): 자동으로 합치지 않고 알리기만 한다
    $byLabel = @{}
    foreach ($s in @($global:FFScopes)) {
        if (-not (Test-FFDriveScope $s)) { continue }
        $lk = Get-FFLabelKey $s.Name
        if (-not $lk -or -not ([string]$s.Unc).StartsWith('\\')) { continue }
        if ($byLabel.ContainsKey($lk)) {
            [void]$rep.Add(('확인 필요: [{0}] 와 [{1}] 의 이름이 같지만 네트워크 경로가 다릅니다. 같은 폴더라면 범위 설정에서 하나를 지우십시오.' -f $byLabel[$lk], $s.Name))
        }
        else { $byLabel[$lk] = [string]$s.Name }
    }

    # ---- 3. 드라이브 아래 범위(팀·내 경로): UNC 기록이 있으면 그것을, 없으면(vF6) 문자 이동표를 따라 옮긴다
    $prefer = @($global:FFScopes | Where-Object { Test-FFDriveScope $_ } | ForEach-Object { $q = Get-FFRootForm $_.Path; if ($q -match '^[A-Z]:\\$') { $q.Substring(0, 1) } })
    foreach ($s in @($global:FFScopes)) {
        if (Test-FFDriveScope $s) { continue }
        if (-not $s.Path) { continue }
        $p = Get-FFRootForm $s.Path
        if (Test-FFLocal $p) { continue }
        $np = ''
        if (([string]$s.Unc).StartsWith('\\')) {
            if ((Get-FFUncKey (Get-FFCanon $p)) -ne (Get-FFUncKey $s.Unc)) { $np = Convert-FFUncToPath $s.Unc $map $prefer }
        }
        elseif ($p -match '^([A-Z]):\\' -and $letterMap.ContainsKey($p.Substring(0, 1))) {
            $to = [string]$letterMap[$p.Substring(0, 1)]
            if ($to.Length -eq 1) { $np = Get-FFRootForm ($to + ':' + $p.Substring(2)) }
            else { $np = Get-FFRootForm ($to + $p.Substring(2)) }
        }
        if ($np -and $np -ne $p) {
            $sx = Get-FFIdxPath ([string]$s.Id) 'ffx'
            if ($sx -and (Test-Path -LiteralPath $sx)) {
                if (-not (Move-FFIndexRoot ([string]$s.Id) $np)) { Remove-FFIdxFiles ([string]$s.Id) }
            }
            [void]$rep.Add(('[{0}] {1} → {2}' -f $s.Name, $p, $np))
            $s.Path = $np
            $s.Unc = ''
            $changed = $true
        }
    }

    if ($changed) {
        $global:FFRt.Meta.Clear()
        $global:FFRt.PathOk.Clear()
        $global:FFRt.Canon.Clear()
        Save-FFConfig      # 여기서 UNC 기록이 없던 범위도 새 경로 기준으로 기록된다
    }
    $global:FFRt.DriveReport = @($rep)
    foreach ($x in $rep) { Write-Host ('  [드라이브 정리] ' + $x) -ForegroundColor Yellow }
    return , @($rep)
}

# 드라이브 연결 점검표 (-Fix: 진행 중인 색인을 멈추고 지금 다시 정리)
function ffdrives {
    param([switch]$Fix)
    if ($Fix) {
        Stop-FFJobs
        [void](Repair-FFDrives)
        Sync-FFDrives
        Reset-FFAfterEdit
        if ($global:FFRt.DriveReport.Count -eq 0) { Write-Host '바꿀 것이 없습니다.' -ForegroundColor Green }
    }
    Write-Host '--- 지금 연결된 드라이브 ---' -ForegroundColor Cyan
    foreach ($m in (Get-FFDriveMap)) {
        $u = [string]$m.Unc
        if (-not $u) { $u = '(' + $m.Type + ')' }
        '{0}:  {1,-34} {2}' -f $m.Letter, $m.Name, $u
    }
    Write-Host '--- 드라이브 범위 (기억한 네트워크 경로 기준) ---' -ForegroundColor Cyan
    foreach ($s in $global:FFScopes) {
        if (-not (Test-FFDriveScope $s)) { continue }
        $p = Get-FFRootForm $s.Path
        $st = '연결됨'
        if (-not (Test-FFPathOk $s -Force)) { $st = '접근 불가' }
        elseif (([string]$s.Unc).StartsWith('\\') -and (Get-FFUncKey (Get-FFCanon $p)) -ne (Get-FFUncKey $s.Unc)) { $st = '문자 불일치 → ffdrives -Fix' }
        '{0,-30} {1,-6} {2,-40} {3}' -f $s.Name, $p, $s.Unc, $st
    }
}

# ---------------------------------------------------------------------
# 4. 색인 (파일 · 요약 · 메모리 · 작업 대기열)
# ---------------------------------------------------------------------
function Get-FFIdxPath {
    param([string]$Id, [string]$Ext = 'ffx')
    $d = Get-FFDataDir
    if (-not $d) { return $null }
    return (Join-Path (Join-Path $d 'idx6') ($Id + '.' + $Ext))
}

# 색인 요약(건수·생성 시각). 범위 경로가 바뀌었으면 무효로 본다.
function Get-FFMeta {
    param([string]$Id)
    if ($global:FFRt.Meta.ContainsKey($Id)) { return $global:FFRt.Meta[$Id] }
    $m = $null
    $s = Get-FFScope $Id
    $xf = Get-FFIdxPath $Id 'ffx'
    if ($s -and $xf -and (Test-Path -LiteralPath $xf)) {
        $m = [FindAll7.IndexMeta]::Read((Get-FFIdxPath $Id 'meta'))
        if ($m -and -not ([string]$m.Root).Equals((Get-FFRootForm $s.Path), [StringComparison]::OrdinalIgnoreCase)) { $m = $null }
    }
    $global:FFRt.Meta[$Id] = $m
    return $m
}

function Remove-FFIdxFiles {
    param([string]$Id)
    foreach ($ext in @('ffx', 'meta', 'ffx.tmp', 'meta.tmp')) {
        $f = Get-FFIdxPath $Id $ext
        if ($f -and (Test-Path -LiteralPath $f)) { Remove-Item -LiteralPath $f -Force -ErrorAction SilentlyContinue }
    }
    $global:FFRt.Meta.Remove($Id)
    $global:FFRt.Idx.Remove($Id)
    $global:FFRt.IdxStamp.Remove($Id)
}

# 목록에 없는 범위의 색인 파일과 남은 임시 파일을 정리한다.
function Remove-FFOrphans {
    $d = Get-FFDataDir
    if (-not $d) { return }
    $ids = @{}
    foreach ($s in $global:FFScopes) { $ids[[string]$s.Id] = $true }
    $busy = @{}
    foreach ($j in $global:FFRt.Jobs) { $busy[[string]$j.Tag] = $true }
    foreach ($f in @(Get-ChildItem -LiteralPath (Join-Path $d 'idx6') -File -ErrorAction SilentlyContinue)) {
        $id = $f.Name.Split('.')[0]
        if ($busy.ContainsKey($id)) { continue }
        if (-not $ids.ContainsKey($id) -or $f.Name.EndsWith('.tmp')) { Remove-Item -LiteralPath $f.FullName -Force -ErrorAction SilentlyContinue }
    }
}

function Start-FFLoad {
    param([string]$Id)
    if ($global:FFRt.Loads.ContainsKey($Id)) { return }
    $m = Get-FFMeta $Id
    if (-not $m) { return }
    if ($global:FFRt.Idx.ContainsKey($Id) -and $global:FFRt.IdxStamp[$Id] -eq $m.BuiltUtcTicks) { return }
    $global:FFRt.LoadStamp[$Id] = $m.BuiltUtcTicks
    $global:FFRt.Loads[$Id] = [FindAll7.IndexLoad]::Begin((Get-FFIdxPath $Id 'ffx'), $Id)
}

function Update-FFLoads {
    $msgs = New-Object System.Collections.ArrayList
    foreach ($id in @($global:FFRt.Loads.Keys)) {
        $l = $global:FFRt.Loads[$id]
        if (-not $l.Done) { continue }
        $global:FFRt.Loads.Remove($id)
        if ($l.Result) {
            $global:FFRt.Idx[$id] = $l.Result
            $global:FFRt.IdxStamp[$id] = $global:FFRt.LoadStamp[$id]
        }
        else {
            [void]$msgs.Add(('색인 파일을 읽지 못해 다시 만듭니다 ({0}): {1}' -f (Get-FFName $id), $l.Error))
            Remove-FFIdxFiles $id
            Request-FFIndex @($id)
        }
    }
    return , $msgs.ToArray()
}

# 색인 객체를 돌려준다. 아직 메모리에 없으면 불러올 때까지 기다린다 ($Pump: 창이 멈추지 않게).
function Get-FFIndexObj {
    param([string]$Id, [scriptblock]$Pump)
    $m = Get-FFMeta $Id
    if (-not $m) { return $null }
    $have = $global:FFRt.Idx.ContainsKey($Id)
    if ($have -and $global:FFRt.IdxStamp[$Id] -eq $m.BuiltUtcTicks) { return $global:FFRt.Idx[$Id] }
    Start-FFLoad $Id
    if ($have) { return $global:FFRt.Idx[$Id] }   # 새 버전은 배경에서 교체, 이번 검색은 기존 색인으로
    $l = $global:FFRt.Loads[$Id]
    while ($l -and -not $l.Done) {
        if ($Pump) { & $Pump }
        Start-Sleep -Milliseconds 40
    }
    [void](Update-FFLoads)
    if ($global:FFRt.Idx.ContainsKey($Id)) { return $global:FFRt.Idx[$Id] }
    return $null
}

function Get-FFRunning {
    param([string]$Id)
    foreach ($j in $global:FFRt.Jobs) { if ([string]$j.Tag -eq $Id) { return $j } }
    return $null
}

function Get-FFExclusions {
    param([string[]]$Roots)
    $names = New-Object System.Collections.ArrayList
    foreach ($n in $global:FFCfg.Exclude) { if ($n) { [void]$names.Add([string]$n) } }
    $pre = New-Object System.Collections.ArrayList
    $rp = New-Object System.Collections.ArrayList
    $seen = @{}
    foreach ($r in $Roots) {
        if (-not (Test-FFLocal $r)) { continue }
        $L = $r.Substring(0, 1).ToUpper()
        if ($seen.ContainsKey($L)) { continue }
        $seen[$L] = $true
        [void]$rp.Add($L + ':\')
        foreach ($sub in $global:FFLocalSkip) { [void]$pre.Add($L + ':\' + $sub) }
    }
    if ($seen.Count -gt 0) { foreach ($n in $global:FFLocalSkipNames) { [void]$names.Add($n) } }
    return @{ Names = [string[]]$names.ToArray(); Prefixes = [string[]]$pre.ToArray(); Reparse = [string[]]$rp.ToArray() }
}

function Sort-FFPend {
    $order = @{}
    for ($i = 0; $i -lt $global:FFScopes.Count; $i++) { $order[[string]$global:FFScopes[$i].Id] = $i }
    $sorted = @($global:FFRt.Pend | Sort-Object { if ($order.ContainsKey([string]$_)) { $order[[string]$_] } else { 99999 } })
    $global:FFRt.Pend.Clear()
    foreach ($x in $sorted) { [void]$global:FFRt.Pend.Add([string]$x) }
}

# 범위들의 색인을 요청한다. 하위 범위는 담당 색인(상위)으로 바꿔 넣고, 우선순위 순으로 정렬한다.
function Request-FFIndex {
    param([string[]]$Ids)
    foreach ($id in $Ids) {
        $s = Get-FFScope $id
        if (-not $s) { continue }
        $o = Get-FFOwner $s.Path
        if (-not $o) { continue }
        if (Get-FFRunning $o.Id) { continue }
        if ($global:FFRt.Pend.Contains([string]$o.Id)) { continue }
        [void]$global:FFRt.Pend.Add([string]$o.Id)
    }
    Sort-FFPend
    Start-FFNextJobs
}

function Start-FFNextJobs {
    $max = [Math]::Max(1, [int]$global:FFCfg.IndexJobs)
    while ($global:FFRt.Jobs.Count -lt $max -and $global:FFRt.Pend.Count -gt 0) {
        $id = [string]$global:FFRt.Pend[0]
        $global:FFRt.Pend.RemoveAt(0)
        [void](Start-FFIndexJob $id)
    }
}

function Start-FFIndexJob {
    param([string]$Id)
    $s = Get-FFScope $Id
    if (-not (Test-FFEligible $s)) { return $null }
    if (Get-FFRunning $Id) { return $null }
    $xf = Get-FFIdxPath $Id 'ffx'
    if (-not $xf) { return $null }
    if (-not (Test-FFPathOk $s)) {
        [void]$global:FFRt.Msgs.Add(('{0}: 경로에 접근할 수 없어 색인을 건너뜁니다.' -f $s.Name))
        return $null
    }
    $root = Get-FFRootForm $s.Path
    $ex = Get-FFExclusions @($root)
    $j = New-Object FindAll7.ScanJob
    $j.Tag = [string]$Id
    $j.Roots = [string[]]@($root)
    $j.OutFile = $xf
    $j.MetaFile = (Get-FFIdxPath $Id 'meta')
    $j.ExcludeNames = $ex.Names
    $j.ExcludePrefixes = $ex.Prefixes
    $j.SkipReparseUnder = $ex.Reparse
    $j.Threads = [int]$global:FFCfg.BgThreads
    $j.LowPriority = $true
    $j.Start()
    [void]$global:FFRt.Jobs.Add($j)
    return $j
}

# 진행 상황. 직전 색인 건수가 있으면 그것을 분모로 % 를 낸다.
function Get-FFJobInfo {
    param($j)
    $id = [string]$j.Tag
    $nm = Get-FFName $id
    $prev = Get-FFMeta $id
    if ($prev -and $prev.Items -gt 0) {
        $p = [int][Math]::Min(99, [Math]::Floor(100.0 * $j.Items / $prev.Items))
        return @{ Pct = $p; First = $false; Text = ('{0} {1}% ({2}/{3})' -f $nm, $p, (Format-FFNum $j.Items), (Format-FFNum $prev.Items)) }
    }
    $p = 0
    if ($j.DirsFound -gt 0) { $p = [int][Math]::Min(99, [Math]::Floor(100.0 * $j.DirsDone / $j.DirsFound)) }
    return @{ Pct = $p; First = $true; Text = ('{0} 첫 색인 {1}건 · 폴더 {2}/{3} (추정 {4}%)' -f $nm, (Format-FFNum $j.Items), (Format-FFNum $j.DirsDone), (Format-FFNum $j.DirsFound), $p) }
}

# 타이머·콘솔에서 주기적으로 호출: 끝난 작업 정리, 다음 작업 시작, 불러오기 완료 반영. 알림 문구를 돌려준다.
function Update-FFJobs {
    $msgs = New-Object System.Collections.ArrayList
    foreach ($m in $global:FFRt.Msgs) { [void]$msgs.Add($m) }
    $global:FFRt.Msgs.Clear()
    foreach ($j in @($global:FFRt.Jobs)) {
        if (-not $j.Done) { continue }
        $global:FFRt.Jobs.Remove($j)
        $id = [string]$j.Tag
        $nm = Get-FFName $id
        $global:FFRt.Meta.Remove($id)
        if ($j.Completed) {
            $skip = ''
            if ($j.Skipped -gt 0) { $skip = (' · 접근 불가 폴더 {0:N0}개' -f $j.Skipped) }
            [void]$msgs.Add(('{0} 색인 완료 - {1}건 / {2}{3}' -f $nm, (Format-FFNum $j.Items), (Format-FFSec $j.Seconds), $skip))
            if ($global:FFRt.Idx.ContainsKey($id) -or $global:FFRt.Want.ContainsKey($id)) { Start-FFLoad $id }
        }
        elseif ($j.Error) {
            $e = [string]$j.Error
            if ($e -eq 'NO_ROOT') { $e = '경로에 접근할 수 없습니다' }
            [void]$msgs.Add(('{0} 색인 실패 - {1}' -f $nm, $e))
        }
    }
    Start-FFNextJobs
    foreach ($x in (Update-FFLoads)) { [void]$msgs.Add($x) }
    return , $msgs.ToArray()
}

function Stop-FFJobs {
    foreach ($j in @($global:FFRt.Jobs)) { $j.Stop = $true }
    foreach ($j in @($global:FFRt.Jobs)) { [void]$j.Wait(5000) }
    $global:FFRt.Jobs.Clear()
    $global:FFRt.Pend.Clear()
}

# 없거나 오래된 색인을 우선순위 순으로 대기열에 넣는다. 넣은 Id 목록을 돌려준다.
function Invoke-FFAutoIndex {
    if (-not $global:FFCfg.StartupIndex) { return , @() }
    $q = @()
    foreach ($s in $global:FFScopes) {
        if (-not (Test-FFEligible $s)) { continue }
        if (Get-FFRunning $s.Id) { continue }
        if ($global:FFRt.Pend.Contains([string]$s.Id)) { continue }
        if (-not (Test-FFPathOk $s)) { continue }   # 끊긴 드라이브는 건너뜀 (5분 캐시)
        $m = Get-FFMeta $s.Id
        $stale = (-not $m) -or ($global:FFCfg.RefreshHours -gt 0 -and $m.AgeHours -gt $global:FFCfg.RefreshHours) -or ($m -and $m.Format -lt 7)
        if ($stale) { $q += [string]$s.Id }
    }
    if ($q.Count -gt 0) { Request-FFIndex $q }
    return , $q
}

# 범위 설정을 바꾼 뒤: 캐시를 비우고, 맞지 않게 된 작업·색인을 정리하고, 필요한 색인을 다시 요청한다.
function Reset-FFAfterEdit {
    $global:FFRt.Meta.Clear()
    $global:FFRt.PathOk.Clear()
    $global:FFRt.Canon.Clear()
    foreach ($j in @($global:FFRt.Jobs)) {
        $s = Get-FFScope ([string]$j.Tag)
        $keep = (Test-FFEligible $s) -and ((Get-FFRootForm $s.Path) -eq [string]$j.Roots[0])
        if (-not $keep) { $j.Stop = $true }
    }
    foreach ($id in @($global:FFRt.Pend)) {
        if (-not (Test-FFEligible (Get-FFScope $id))) { $global:FFRt.Pend.Remove($id) }
    }
    foreach ($id in @($global:FFRt.Idx.Keys)) {
        if (-not (Test-FFEligible (Get-FFScope $id)) -or -not (Get-FFMeta $id)) {
            $global:FFRt.Idx.Remove($id)
            $global:FFRt.IdxStamp.Remove($id)
        }
    }
    Remove-FFOrphans
    Sort-FFPend
    [void](Invoke-FFAutoIndex)
}

# ---------------------------------------------------------------------
# 5. 상태 문구 · 검색 수준(%)
# ---------------------------------------------------------------------
function Get-FFStatusText {
    param($s)
    if (-not $s.Path) { return '경로 없음 (패턴으로 찾기 필요)' }
    $o = Get-FFOwner $s.Path
    if (-not $o) { return '색인 안 함 (실시간 검색)' }
    if ($o.Id -ne $s.Id) { return ('상위 색인 사용: ' + $o.Name) }
    $m = Get-FFMeta $s.Id
    $j = Get-FFRunning $s.Id
    $t = ''
    if ($m) {
        $t = ('색인 {0}건 · {1} 전' -f (Format-FFNum $m.Items), (Format-FFAge $m.AgeHours))
        if ($m.Skipped -gt 0) { $t += (' · 접근 불가 {0:N0}' -f $m.Skipped) }
    }
    if ($j) {
        $ji = Get-FFJobInfo $j
        if ($t) { $t += (' · 갱신 중 ' + $ji.Pct + '%') } else { $t = ('색인 중 ' + $ji.Pct + '%') }
    }
    elseif (-not $m) {
        if ($global:FFRt.Pend.Contains([string]$s.Id)) { $t = '색인 대기' } else { $t = '색인 없음' }
    }
    return $t
}

function Get-FFNodeSuffix {
    param($s)
    if (-not $s.Path) { return '  (경로 없음)' }
    $o = Get-FFOwner $s.Path
    if (-not $o) { return '  (실시간)' }
    $j = Get-FFRunning $o.Id
    $m = Get-FFMeta $o.Id
    if (-not $m) {
        if ($j) { return ('  [색인 중 ' + (Get-FFJobInfo $j).Pct + '%]') }
        if ($global:FFRt.Pend.Contains([string]$o.Id)) { return '  (색인 대기)' }
        return '  (미색인)'
    }
    if ($j -and $o.Id -eq $s.Id) { return ('  [갱신 ' + (Get-FFJobInfo $j).Pct + '%]') }
    return ''
}

# 검색 수준: 선택한 범위 중 "지금 색인으로 즉시 검색되는 비율" (직전 색인 건수로 가중)
#   - 범위마다 담당 색인(자신 또는 상위 드라이브)을 찾고, 그 색인이 있으면 검색 가능으로 본다
#   - 가중치 = 그 색인의 직전 건수. 처음 만드는 중이면 지금까지 센 건수, 모르면 평균
function Get-FFCoverage {
    param([string[]]$Targets)
    $Targets = Expand-FFLinkTargets $Targets      # vF9: 바로가기 대상 폴더 포함
    $units = [ordered]@{}
    foreach ($t in $Targets) {
        $s = Get-FFScope $t
        $path = $null; $name = $null
        if ($s) { $path = $s.Path; $name = $s.Name } elseif ($t) { $path = $t; $name = $t }
        if (-not $path) { continue }
        $o = Get-FFOwner $path
        if ($o) { if (-not $units.Contains([string]$o.Id)) { $units[[string]$o.Id] = @{ S = $o; Live = $false; Name = $o.Name } } }
        else { $units['live:' + $path] = @{ S = $null; Live = $true; Name = $name } }
    }
    if ($units.Count -eq 0) { return $null }
    $rows = @()
    $known = @()
    foreach ($k in $units.Keys) {
        $u = $units[$k]
        $r = @{ Name = $u.Name; W = 0.0; Ready = $false; State = '' }
        if ($u.Live) { $r.State = '색인 안 함 → 실시간' }
        else {
            $m = Get-FFMeta $u.S.Id
            $j = Get-FFRunning $u.S.Id
            if ($m) {
                $r.Ready = $true
                $r.W = [double]$m.Items
                $r.State = ('색인 {0}건 · {1} 전' -f (Format-FFNum $m.Items), (Format-FFAge $m.AgeHours))
                if ($j) { $r.State += (' · 갱신 중 ' + (Get-FFJobInfo $j).Pct + '%') }
            }
            elseif ($j) {
                $ji = Get-FFJobInfo $j
                $r.W = [double]$j.Items
                $r.State = ('첫 색인 중 ' + $ji.Pct + '% → 그동안 실시간')
            }
            elseif ($global:FFRt.Pend.Contains([string]$u.S.Id)) { $r.State = '색인 대기 → 그동안 실시간' }
            else { $r.State = '색인 없음 → 실시간' }
        }
        if ($r.Ready -and $r.W -gt 0) { $known += $r.W }
        $rows += $r
    }
    $avg = 1.0
    if ($known.Count -gt 0) { $avg = ($known | Measure-Object -Average).Average }
    $tot = 0.0
    $ok = 0.0
    foreach ($r in $rows) {
        $w = $r.W
        if (-not $r.Ready -and $w -lt $avg) { $w = $avg }
        if ($w -le 0) { $w = $avg }
        $tot += $w
        if ($r.Ready) { $ok += $w }
    }
    $pct = 0
    if ($tot -gt 0) { $pct = [int][Math]::Floor(100.0 * $ok / $tot) }
    $lines = @($rows | ForEach-Object { '{0}: {1}' -f $_.Name, $_.State })
    $miss = @($rows | Where-Object { -not $_.Ready } | ForEach-Object { $_.Name })
    return @{ Pct = $pct; Lines = $lines; Missing = $miss }
}

# ---------------------------------------------------------------------
# 6. 검색 계획 · 실행
# ---------------------------------------------------------------------
# 대상(범위 Id 또는 경로)을 "색인으로 찾을 부분"과 "실시간으로 찾을 부분"으로 나눈다.
#   Mode: auto = 색인 있는 곳은 색인, 없는 곳은 실시간 / idx = 색인만 / live = 전부 실시간
function Get-FFPlan {
    param([string[]]$Targets, [string]$Mode = 'auto')
    $Targets = Expand-FFLinkTargets $Targets      # vF9: 바로가기 대상 폴더 포함
    $items = @()
    foreach ($t in $Targets) {
        $s = Get-FFScope $t
        if ($s) {
            if ($s.Path) { $items += @{ Path = (Get-FFRootForm $s.Path); Canon = (Get-FFCanon $s.Path); Name = [string]$s.Name } }
        }
        elseif ($t) {
            $p = Get-FFRootForm $t
            $items += @{ Path = $p; Canon = (Get-FFCanon $p); Name = $p }
        }
    }
    # 다른 대상의 하위인 대상은 뺀다 (드라이브와 그 안의 팀을 함께 골라도 결과가 중복되지 않게)
    $keep = @()
    for ($i = 0; $i -lt $items.Count; $i++) {
        $dup = $false
        for ($k = 0; $k -lt $items.Count; $k++) {
            if ($i -eq $k) { continue }
            $a = [string]$items[$i].Canon
            $b = [string]$items[$k].Canon
            if ([FindAll7.Util]::IsUnder($a, $b)) {
                if ($a.Length -ne $b.Length -or $k -lt $i) { $dup = $true; break }
            }
        }
        if (-not $dup) { $keep += $items[$i] }
    }
    $idx = @()
    $live = @()
    $missing = @()
    foreach ($it in $keep) {
        $o = $null
        if ($Mode -ne 'live') { $o = Get-FFOwner $it.Path }
        if ($o -and (Get-FFMeta $o.Id)) {
            $pre = ''
            if ((Get-FFCanon $o.Path).Length -lt $it.Canon.Length) { $pre = Convert-FFToOwner $it.Path $o.Path }
            $idx += @{ Id = [string]$o.Id; Prefix = $pre; Name = $it.Name }
        }
        elseif ($Mode -eq 'idx') { $missing += $it.Name }
        else { $live += $it.Path }
    }
    return @{ Idx = $idx; Live = $live; Missing = $missing }
}

function Invoke-FFIndexSearch {
    param($Plan, $Q, $PQ, [string[]]$Exts, [bool]$WantFile, [bool]$WantDir, [int]$Max, [long]$Cut, [scriptblock]$Pump)
    $list = New-Object 'System.Collections.Generic.List[FindAll7.Hit]'
    $ex = [string[]]@(@($Exts) | Where-Object { $_ })
    foreach ($part in $Plan.Idx) {
        if ($Max -gt 0 -and $list.Count -ge $Max) { break }
        $ix = Get-FFIndexObj -Id $part.Id -Pump $Pump
        if (-not $ix) { continue }
        [void]$ix.Search([string]$part.Prefix, $Q, $PQ, $ex, $WantFile, $WantDir, $Max, $Cut, $list)
    }
    return , $list
}

function Start-FFLive {
    param([string[]]$Roots, $Q, $PQ, [string[]]$Exts, [bool]$WantFile, [bool]$WantDir, [int]$Max, [long]$Cut)
    $ex = [string[]]@(@($Exts) | Where-Object { $_ })
    $xc = Get-FFExclusions $Roots
    $j = New-Object FindAll7.ScanJob
    $j.Roots = [string[]]@($Roots)
    $j.Q = $Q
    if ($PQ) { $j.PQ = $PQ }
    $j.Exts = $ex
    $j.Patterns = [FindAll7.ScanJob]::MakePatterns($Q, $ex)
    $j.WantFile = $WantFile
    $j.WantDir = $WantDir
    $j.Max = $Max
    $j.CutTicks = $Cut
    $j.ExcludeNames = $xc.Names
    $j.ExcludePrefixes = $xc.Prefixes
    $j.SkipReparseUnder = $xc.Reparse
    $j.Threads = [int]$global:FFCfg.Threads
    $j.Start()
    return $j
}

# ---------------------------------------------------------------------
# 7. 콘솔 명령
# ---------------------------------------------------------------------
# 콘솔 범위 토큰 → 범위 Id 또는 경로
#   all/전체 · 드라이브 문자(W) · 범위 이름/Id/별칭(re1) · 그룹 이름 · re/부동산 · dev/개발 · 경로
function Resolve-FFTargets {
    param([string[]]$Tokens)
    $out = New-Object System.Collections.ArrayList
    foreach ($t0 in $Tokens) {
        $t = ([string]$t0).Trim().Trim('"')
        if (-not $t) { continue }
        $hit = @()
        if ($t -match '^(all|전체)$') { $hit = @($global:FFScopes | Where-Object { $_.Show -and $_.Path } | ForEach-Object { $_.Id }) }
        elseif ($t -match '^(re|부동산)$') { $hit = @($global:FFScopes | Where-Object { $_.Alias -match '^re\d' -and $_.Path } | ForEach-Object { $_.Id }) }
        elseif ($t -match '^(dev|개발)$') { $hit = @($global:FFScopes | Where-Object { $_.Alias -match '^dev\d' -and $_.Path } | ForEach-Object { $_.Id }) }
        elseif ($t -match '^[A-Za-z]:?$') {
            $root = $t.Substring(0, 1).ToUpper() + ':\'
            $hit = @($global:FFScopes | Where-Object { (Get-FFRootForm $_.Path) -eq $root } | Select-Object -First 1 | ForEach-Object { $_.Id })
            if ($hit.Count -eq 0) { $hit = @($root) }
        }
        elseif ($t -match '^[A-Za-z]:\\' -or $t.StartsWith('\\')) { $hit = @(Get-FFRootForm $t) }
        else {
            $s = @($global:FFScopes | Where-Object { $_.Id -eq $t -or $_.Name -eq $t -or $_.Alias -eq $t })
            if ($s.Count -eq 0) { $s = @($global:FFScopes | Where-Object { $_.Group -eq $t }) }
            if ($s.Count -eq 0) {
                $pat = '*' + [System.Management.Automation.WildcardPattern]::Escape($t) + '*'
                $s = @($global:FFScopes | Where-Object { $_.Name -like $pat })
            }
            $hit = @($s | ForEach-Object { $_.Id })
            if ($hit.Count -eq 0) { Write-Warning "알 수 없는 범위: $t" }
        }
        foreach ($h in $hit) { if ($h -and -not $out.Contains([string]$h)) { [void]$out.Add([string]$h) } }
    }
    return , $out.ToArray()
}

function ffscope {
    param(
        [string]$Add, [string]$Name, [string]$Group = '내 경로', [switch]$Index,
        [string]$Remove,
        [string[]]$Priority
    )
    if ($Add) {
        $s = Add-FFScope -Path $Add -Name $Name -Group $Group -Index ([bool]$Index)
        if ($s) {
            Write-Host ('범위 추가: [{0}] {1} -> {2}' -f $s.Group, $s.Name, $s.Path) -ForegroundColor Green
            Reset-FFAfterEdit
        }
        return
    }
    if ($Remove) {
        foreach ($id in (Resolve-FFTargets @($Remove))) {
            $s = Get-FFScope $id
            if ($s) { Remove-FFScope $id; Write-Host ('범위 삭제: ' + $s.Name) -ForegroundColor Yellow }
        }
        return
    }
    if ($Priority) {
        $first = New-Object System.Collections.ArrayList
        foreach ($id in (Resolve-FFTargets $Priority)) { $s = Get-FFScope $id; if ($s -and -not $first.Contains($s)) { [void]$first.Add($s) } }
        $rest = @($global:FFScopes | Where-Object { -not $first.Contains($_) })
        $global:FFScopes.Clear()
        foreach ($s in $first) { [void]$global:FFScopes.Add($s) }
        foreach ($s in $rest) { [void]$global:FFScopes.Add($s) }
        Save-FFConfig
        Sort-FFPend
        Write-Host '우선순위를 바꿨습니다.' -ForegroundColor Green
    }
    $i = 0
    foreach ($s in $global:FFScopes) {
        $i++
        $ix = '-'
        if ($s.Index) { $ix = '색인' }
        '{0,2}. {1,-10} {2,-26} {3,-4} {4,-34} {5}' -f $i, $s.Group, $s.Name, $ix, (Get-FFStatusText $s), $s.Path
    }
}

function fffav {
    param([string]$Add, [string]$Name, [string]$Remove)
    if ($Add) { ffscope -Add $Add -Name $Name; return }
    if ($Remove) { ffscope -Remove $Remove; return }
    ffscope
}

function ffmap { ffscope }

function ffindex {
    param([Parameter(Position = 0)][string[]]$Scope, [switch]$All, [switch]$NoWait)
    $ids = @()
    if ($All -or -not $Scope) { $ids = @($global:FFScopes | Where-Object { Test-FFEligible $_ } | ForEach-Object { [string]$_.Id }) }
    else { $ids = @((Resolve-FFTargets $Scope) | Where-Object { Get-FFScope $_ }) }
    if ($ids.Count -eq 0) { Write-Warning '색인할 범위가 없습니다. ffscope 로 "색인" 이 켜진 범위를 확인하십시오.'; return }
    Request-FFIndex $ids
    if ($NoWait) { Write-Host '배경에서 색인합니다. (창을 열어두거나 이 콘솔을 닫지 마십시오)' -ForegroundColor DarkGray; return }
    while ($global:FFRt.Jobs.Count -gt 0 -or $global:FFRt.Pend.Count -gt 0) {
        foreach ($m in (Update-FFJobs)) { Write-Host "  $m" -ForegroundColor Green }
        $j = @($global:FFRt.Jobs) | Select-Object -First 1
        if ($j) {
            $ji = Get-FFJobInfo $j
            Write-Progress -Activity '색인' -Status $ji.Text -PercentComplete $ji.Pct -CurrentOperation ([string]$j.Current)
        }
        Start-Sleep -Milliseconds 300
    }
    foreach ($m in (Update-FFJobs)) { Write-Host "  $m" -ForegroundColor Green }
    Write-Progress -Activity '색인' -Completed
}

function ffdiag {
    Write-Host ('데이터 폴더: ' + (Get-FFDataDir)) -ForegroundColor Cyan
    Write-Host ('설정: 갱신 {0}시간 / 색인 스레드 {1} / 동시 색인 {2} / 실시간 스레드 {3} / 실행 시 자동 색인 {4}' -f `
            $global:FFCfg.RefreshHours, $global:FFCfg.BgThreads, $global:FFCfg.IndexJobs, $global:FFCfg.Threads, $global:FFCfg.StartupIndex) -ForegroundColor Cyan
    Write-Host ('제외 폴더 이름: ' + ($global:FFCfg.Exclude -join ', ')) -ForegroundColor Cyan
    Write-Host ('목록에서 뺀 드라이브: ' + ($global:FFIgnoreDrives -join ', ')) -ForegroundColor Cyan
    Write-Host '--- 범위 (위가 색인 우선) ---' -ForegroundColor Cyan
    ffscope
    ffdrives
    Write-Host '--- 메모리에 올린 색인 ---' -ForegroundColor Cyan
    foreach ($k in @($global:FFRt.Idx.Keys)) { '{0,-6} {1,-24} 항목 {2,12:N0}  폴더 {3,10:N0}' -f $k, (Get-FFName $k), $global:FFRt.Idx[$k].Count, $global:FFRt.Idx[$k].DirCount }
    Write-Host '--- 진행 중 / 대기 ---' -ForegroundColor Cyan
    foreach ($j in @($global:FFRt.Jobs)) { (Get-FFJobInfo $j).Text }
    if ($global:FFRt.Pend.Count -gt 0) { '대기: ' + ((@($global:FFRt.Pend) | ForEach-Object { Get-FFName $_ }) -join ' → ') }
    Write-Host ('메모리 사용: {0:N0} MB' -f ([GC]::GetTotalMemory($false) / 1MB)) -ForegroundColor Cyan
}

$global:FFNameWidth = 40

$global:FFPad = {
    param([string]$s, [int]$w)
    $len = 0; $out = ''
    foreach ($c in $s.ToCharArray()) {
        $u = [int]$c
        $cw = if ($u -ge 0x1100 -and ($u -le 0x115F -or ($u -ge 0x2E80 -and $u -le 0xA4CF) -or ($u -ge 0xAC00 -and $u -le 0xD7A3) -or ($u -ge 0xF900 -and $u -le 0xFAFF) -or ($u -ge 0xFF00 -and $u -le 0xFF60))) { 2 } else { 1 }
        if ($len + $cw -gt $w) { $out += '~'; $len += 1; break }
        $out += $c; $len += $cw
    }
    $out + (' ' * [Math]::Max(0, $w - $len))
}

$global:FFHead = {
    $w = $global:FFNameWidth
    Write-Host ('{0,4} {1} {2,10} {3,-14} {4}' -f 'No', (& $global:FFPad '이름' $w), '크기(KB)', '수정일', '경로') -ForegroundColor DarkGray
    Write-Host ('-' * ($w + 45)) -ForegroundColor DarkGray
}

$global:FFRow = {
    param($i, $r)
    $sz = if ($r.Type -eq 'DIR') { '<DIR>' } elseif ($null -ne $r.SizeKB) { '{0:N0}' -f $r.SizeKB } else { '' }
    $md = if ($r.Modified) { '{0:yy-MM-dd HH:mm}' -f $r.Modified } else { '' }
    Write-Host ('{0,4} ' -f $i) -ForegroundColor DarkGray -NoNewline
    Write-Host ((& $global:FFPad $r.Name $global:FFNameWidth) + ' ') -ForegroundColor $(if ($r.Type -eq 'DIR') { 'Yellow' } else { 'White' }) -NoNewline
    Write-Host ('{0,10} ' -f $sz) -ForegroundColor Gray -NoNewline
    Write-Host ('{0,-14} ' -f $md) -ForegroundColor DarkCyan -NoNewline
    Write-Host $r.Path -ForegroundColor DarkGray
}

function ff {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true, Position = 0)][string]$Query,
        [Parameter(Position = 1)][string[]]$Scope = @('all'),
        [Alias('E')][string[]]$Extension,
        [Alias('In')][string]$InPath,
        [switch]$FolderOnly, [switch]$FileOnly,
        [Alias('Max')][int]$MaxResults = 300,
        [int]$Days = 0,
        [switch]$Live,
        [switch]$IndexOnly,
        [ValidateSet('Date', 'Name', 'Size', 'Path')][string]$Sort
    )
    $q = [FindAll7.Query]::Parse($Query)
    $pq = $null
    if ($InPath) { $pq = [FindAll7.Query]::Parse($InPath) }
    $exts = @()
    if ($Extension) { $exts = @($Extension | ForEach-Object { '.' + $_.TrimStart('.').ToLower() }) }
    $wantFile = -not $FolderOnly
    $wantDir = -not $FileOnly
    $cut = [long]0
    if ($Days -gt 0) { $cut = (Get-Date).AddDays(-$Days).Ticks }

    $targets = Resolve-FFTargets $Scope
    if ($targets.Count -eq 0) { Write-Warning '탐색할 범위가 없습니다. ffscope 로 확인하십시오.'; return }
    $mode = 'auto'
    if ($Live) { $mode = 'live' } elseif ($IndexOnly) { $mode = 'idx' }
    $plan = Get-FFPlan -Targets $targets -Mode $mode
    $cov = Get-FFCoverage $targets

    $all = New-Object System.Collections.ArrayList
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    $src = @()
    if ($plan.Idx.Count -gt 0) {
        $rows = Invoke-FFIndexSearch -Plan $plan -Q $q -PQ $pq -Exts $exts -WantFile $wantFile -WantDir $wantDir -Max $MaxResults -Cut $cut
        foreach ($r in $rows) { [void]$all.Add($r) }
        $src += ('색인 {0}건' -f $all.Count)
    }
    if ($plan.Missing.Count -gt 0) { Write-Warning ('색인이 없어 제외한 범위: ' + ($plan.Missing -join ', ')) }
    $remain = 0
    if ($MaxResults -gt 0) { $remain = $MaxResults - $all.Count }
    if ($plan.Live.Count -gt 0 -and ($MaxResults -le 0 -or $remain -gt 0)) {
        $n0 = $all.Count
        $job = Start-FFLive -Roots $plan.Live -Q $q -PQ $pq -Exts $exts -WantFile $wantFile -WantDir $wantDir -Max $remain -Cut $cut
        $tick = 0
        $item = $null
        while ($true) {
            $done = $job.Done
            while ($job.Results.TryDequeue([ref]$item)) { [void]$all.Add($item) }
            if ($done) { break }
            if ($sw.ElapsedMilliseconds - $tick -ge 400) {
                $tick = $sw.ElapsedMilliseconds
                Write-Progress -Activity "실시간 검색: $Query" -Status ('폴더 {0:N0} | 발견 {1} | {2:N1}초' -f $job.DirsDone, $all.Count, $sw.Elapsed.TotalSeconds) -CurrentOperation ([string]$job.Current)
            }
            Start-Sleep -Milliseconds 50
        }
        Write-Progress -Activity '검색' -Completed
        $src += ('실시간 {0}건 (폴더 {1:N0})' -f ($all.Count - $n0), $job.DirsDone)
    }
    $sw.Stop()

    if ($Sort) {
        $prop = @{ Date = 'Modified'; Name = 'Name'; Size = 'SizeKB'; Path = 'Path' }[$Sort]
        $sorted = @($all.ToArray() | Sort-Object $prop -Descending)
        $all.Clear(); foreach ($r in $sorted) { [void]$all.Add($r) }
    }

    & $global:FFHead
    for ($i = 0; $i -lt $all.Count; $i++) { & $global:FFRow $i $all[$i] }
    $global:F = $all.ToArray()
    $lvl = ''
    if ($cov) { $lvl = ('  검색 수준 {0}%' -f $cov.Pct) }
    Write-Host ("`n[{0}] {1:N1}초{2}   fo <번호>=열기  fd <번호>=폴더" -f ($src -join ' + '), $sw.Elapsed.TotalSeconds, $lvl) -ForegroundColor Green
    if ($cov -and $cov.Pct -lt 100) { foreach ($ln in $cov.Lines) { Write-Host ('   ' + $ln) -ForegroundColor DarkGray } }
}

# 탐색기에서 해당 항목의 위치를 연다. (파일이면 선택된 채로, 폴더면 그 폴더)
function Show-FFInExplorer {
    param([string]$Path)
    if (-not $Path) { return $false }
    try {
        if (Test-Path -LiteralPath $Path -PathType Container) {
            Start-Process explorer.exe -ArgumentList ('"' + $Path.TrimEnd('\') + '"')
            return $true
        }
        if (Test-Path -LiteralPath $Path -PathType Leaf) {
            Start-Process explorer.exe -ArgumentList ('/select,"' + $Path + '"')
            return $true
        }
        $parent = Split-Path -LiteralPath $Path -Parent
        if ($parent -and (Test-Path -LiteralPath $parent)) {
            Start-Process explorer.exe -ArgumentList ('"' + $parent + '"')
            return $true
        }
    }
    catch { }
    return $false
}

function fo { param([int]$n = 0) Invoke-Item -LiteralPath $global:F[$n].Path }
function fd { param([int]$n = 0) [void](Show-FFInExplorer $global:F[$n].Path) }

# ---------------------------------------------------------------------
# 8. 대화상자: 경로 추가·편집 / 범위 설정
# ---------------------------------------------------------------------
function Show-FFPathDialog {
    param([string]$Title = '검색 범위 추가', [string]$Path = '', [string]$Name = '', [string]$Group = '내 경로',
        [bool]$Index = $false, [string[]]$Groups = @(), [switch]$AllowDelete)
    $dlg = New-Object Windows.Forms.Form
    $dlg.Text = $Title
    $dlg.Size = New-Object Drawing.Size(660, 262)
    $dlg.StartPosition = 'CenterParent'
    $dlg.FormBorderStyle = 'FixedDialog'
    $dlg.MaximizeBox = $false; $dlg.MinimizeBox = $false
    $dlg.Font = New-Object Drawing.Font('맑은 고딕', 9)

    $l1 = New-Object Windows.Forms.Label
    $l1.Text = '경로'; $l1.Location = New-Object Drawing.Point(12, 16); $l1.Size = New-Object Drawing.Size(50, 20)
    $tP = New-Object Windows.Forms.TextBox
    $tP.Location = New-Object Drawing.Point(66, 13); $tP.Size = New-Object Drawing.Size(462, 24); $tP.Text = $Path
    $bB = New-Object Windows.Forms.Button
    $bB.Text = '찾아보기'; $bB.Location = New-Object Drawing.Point(536, 12); $bB.Size = New-Object Drawing.Size(92, 26)

    $l2 = New-Object Windows.Forms.Label
    $l2.Text = '이름'; $l2.Location = New-Object Drawing.Point(12, 52); $l2.Size = New-Object Drawing.Size(50, 20)
    $tN = New-Object Windows.Forms.TextBox
    $tN.Location = New-Object Drawing.Point(66, 49); $tN.Size = New-Object Drawing.Size(250, 24); $tN.Text = $Name
    $l2b = New-Object Windows.Forms.Label
    $l2b.Text = '비우면 폴더 이름'; $l2b.Location = New-Object Drawing.Point(322, 52); $l2b.Size = New-Object Drawing.Size(200, 20)
    $l2b.ForeColor = [Drawing.Color]::Gray

    $l3 = New-Object Windows.Forms.Label
    $l3.Text = '그룹'; $l3.Location = New-Object Drawing.Point(12, 88); $l3.Size = New-Object Drawing.Size(50, 20)
    $cG = New-Object Windows.Forms.ComboBox
    $cG.DropDownStyle = 'DropDown'
    $cG.Location = New-Object Drawing.Point(66, 85); $cG.Size = New-Object Drawing.Size(250, 24)
    foreach ($g in $Groups) { if ($g) { [void]$cG.Items.Add([string]$g) } }
    if (-not $cG.Items.Contains('내 경로')) { [void]$cG.Items.Add('내 경로') }
    $cG.Text = $Group

    $cI = New-Object Windows.Forms.CheckBox
    $cI.Text = '이 경로를 따로 색인 (상위 드라이브가 이미 색인 대상이면 꺼 두셔도 같은 색인을 씁니다)'
    $cI.Location = New-Object Drawing.Point(66, 120); $cI.Size = New-Object Drawing.Size(570, 24); $cI.Checked = $Index

    $bOk = New-Object Windows.Forms.Button
    $bOk.Text = '확인'; $bOk.Location = New-Object Drawing.Point(436, 176); $bOk.Size = New-Object Drawing.Size(92, 30)
    $bCa = New-Object Windows.Forms.Button
    $bCa.Text = '취소'; $bCa.Location = New-Object Drawing.Point(536, 176); $bCa.Size = New-Object Drawing.Size(92, 30); $bCa.DialogResult = 'Cancel'
    $bDel = New-Object Windows.Forms.Button
    $bDel.Text = '이 범위 삭제'; $bDel.Location = New-Object Drawing.Point(12, 176); $bDel.Size = New-Object Drawing.Size(110, 30)
    $bDel.Visible = [bool]$AllowDelete

    $res = @{ Delete = $false; Path = ''; Name = ''; Group = ''; Index = $false }
    $bB.Add_Click({
            $fb = New-Object Windows.Forms.FolderBrowserDialog
            $fb.Description = '검색 범위로 쓸 폴더를 고르십시오.'
            if ($tP.Text -and [System.IO.Directory]::Exists($tP.Text)) { $fb.SelectedPath = $tP.Text }
            if ($fb.ShowDialog() -eq 'OK') { $tP.Text = $fb.SelectedPath }
        })
    $bOk.Add_Click({
            $p = Get-FFRootForm $tP.Text
            if (-not $p -or -not [System.IO.Directory]::Exists($p)) {
                [void][Windows.Forms.MessageBox]::Show('폴더 경로가 올바르지 않거나 접근할 수 없습니다.', '경로 확인')
                return
            }
            $res.Path = $p
            $res.Name = $tN.Text.Trim()
            if (-not $res.Name) { $res.Name = [System.IO.Path]::GetFileName($p.TrimEnd('\')) }
            if (-not $res.Name) { $res.Name = $p }
            $res.Group = $cG.Text.Trim()
            if (-not $res.Group) { $res.Group = '내 경로' }
            $res.Index = $cI.Checked
            $dlg.DialogResult = 'OK'
        })
    $bDel.Add_Click({
            $r = [Windows.Forms.MessageBox]::Show('이 범위를 목록에서 뺄까요? (폴더 자체는 지워지지 않습니다)', '삭제', 'YesNo', 'Question')
            if ($r -eq 'Yes') { $res.Delete = $true; $dlg.DialogResult = 'OK' }
        })
    $dlg.Controls.AddRange(@($l1, $tP, $bB, $l2, $tN, $l2b, $l3, $cG, $cI, $bOk, $bCa, $bDel))
    $dlg.AcceptButton = $bOk
    $dlg.CancelButton = $bCa
    $rr = $dlg.ShowDialog()
    $dlg.Dispose()
    if ($rr -ne 'OK') { return $null }
    return $res
}

# 범위 설정: 표 한 장으로 이름·그룹·경로·색인 여부·우선순위(순서)를 관리한다.
function Show-FFScopeDialog {
    $work = New-Object System.Collections.ArrayList
    foreach ($s in $global:FFScopes) {
        [void]$work.Add(@{ Id = $s.Id; Name = $s.Name; Group = $s.Group; Path = $s.Path; Index = [bool]$s.Index; Show = [bool]$s.Show; Pattern = $s.Pattern; Alias = $s.Alias
                Unc = [string]$s.Unc; Orig = [string]$s.Path })
    }
    $ignore = New-Object System.Collections.ArrayList
    foreach ($x in $global:FFIgnoreDrives) { [void]$ignore.Add([string]$x) }

    $D = New-Object Windows.Forms.Form
    $D.Text = '검색 범위 설정  -  표의 순서가 곧 색인 우선순위입니다 (위가 먼저)'
    $D.Size = New-Object Drawing.Size(1120, 640)
    $D.StartPosition = 'CenterParent'
    $D.MinimumSize = New-Object Drawing.Size(900, 480)
    $D.Font = New-Object Drawing.Font('맑은 고딕', 9)

    # ---- 표 ----
    $grid = New-Object Windows.Forms.DataGridView
    $grid.Dock = 'Fill'
    $grid.AllowUserToAddRows = $false
    $grid.AllowUserToDeleteRows = $false
    $grid.AllowUserToResizeRows = $false
    $grid.AllowUserToOrderColumns = $false
    $grid.RowHeadersVisible = $false
    $grid.SelectionMode = 'CellSelect'
    $grid.MultiSelect = $false
    $grid.EditMode = 'EditOnEnter'
    $grid.BackgroundColor = [Drawing.SystemColors]::Window

    $mkText = {
        param([string]$h, [int]$w, [bool]$ro)
        $c = New-Object Windows.Forms.DataGridViewTextBoxColumn
        $c.HeaderText = $h; $c.Width = $w; $c.ReadOnly = $ro; $c.SortMode = 'NotSortable'
        return $c
    }
    $mkChk = {
        param([string]$h, [int]$w)
        $c = New-Object Windows.Forms.DataGridViewCheckBoxColumn
        $c.HeaderText = $h; $c.Width = $w; $c.SortMode = 'NotSortable'
        return $c
    }
    $cNo = & $mkText '순위' 44 $true
    $cShow = & $mkChk '표시' 44
    $cGrp = & $mkText '그룹' 120 $false
    $cName = & $mkText '이름' 210 $false
    $cPath = & $mkText '경로' 260 $false
    $cIdx = & $mkChk '색인' 44
    $cSt = & $mkText '상태' 230 $true
    $cPat = & $mkText '자동탐지 패턴' 150 $false
    $cPath.AutoSizeMode = 'Fill'
    $cPath.MinimumWidth = 160
    foreach ($c in @($cNo, $cShow, $cGrp, $cName, $cPath, $cIdx, $cSt, $cPat)) { [void]$grid.Columns.Add($c) }
    $cSt.DefaultCellStyle.ForeColor = [Drawing.Color]::DimGray
    $cNo.DefaultCellStyle.ForeColor = [Drawing.Color]::DimGray

    $render = {
        param([int]$Sel = -1)
        [void]$grid.EndEdit()
        $grid.Rows.Clear()
        for ($i = 0; $i -lt $work.Count; $i++) {
            $w = $work[$i]
            $saved = Get-FFScope ([string]$w.Id)
            $st = '(새 항목 - 확인 후 반영)'
            if ($saved) { $st = Get-FFStatusText $saved }
            $ri = $grid.Rows.Add()
            $row = $grid.Rows[$ri]
            $row.Cells[0].Value = ($i + 1)
            $row.Cells[1].Value = [bool]$w.Show
            $row.Cells[2].Value = [string]$w.Group
            $row.Cells[3].Value = [string]$w.Name
            $row.Cells[4].Value = [string]$w.Path
            $row.Cells[5].Value = [bool]$w.Index
            $row.Cells[6].Value = $st
            $row.Cells[7].Value = [string]$w.Pattern
            $row.Tag = [string]$w.Id
        }
        if ($Sel -ge 0 -and $Sel -lt $grid.Rows.Count) {
            $grid.CurrentCell = $grid.Rows[$Sel].Cells[3]
        }
    }

    # 표에서 고친 값을 작업 목록에 반영한다.
    $syncBack = {
        [void]$grid.EndEdit()
        foreach ($row in $grid.Rows) {
            $id = [string]$row.Tag
            foreach ($w in $work) {
                if ($w.Id -ne $id) { continue }
                $w.Show = [bool]$row.Cells[1].Value
                $w.Group = ([string]$row.Cells[2].Value).Trim()
                $w.Name = ([string]$row.Cells[3].Value).Trim()
                $w.Path = Get-FFRootForm ([string]$row.Cells[4].Value)
                $w.Index = [bool]$row.Cells[5].Value
                $w.Pattern = ([string]$row.Cells[7].Value).Trim()
                break
            }
        }
    }

    $grid.Add_CurrentCellDirtyStateChanged({
            if ($grid.IsCurrentCellDirty -and ($grid.CurrentCell -is [Windows.Forms.DataGridViewCheckBoxCell])) {
                [void]$grid.CommitEdit([Windows.Forms.DataGridViewDataErrorContexts]::Commit)
            }
        })

    $curIndex = {
        if ($grid.CurrentCell) { return $grid.CurrentCell.RowIndex }
        return -1
    }

    # ---- 오른쪽 버튼 ----
    $side = New-Object Windows.Forms.Panel
    $side.Dock = 'Right'; $side.Width = 160
    $mkBtn = {
        param([string]$t, [int]$y)
        $b = New-Object Windows.Forms.Button
        $b.Text = $t; $b.Location = New-Object Drawing.Point(10, $y); $b.Size = New-Object Drawing.Size(140, 30)
        [void]$side.Controls.Add($b)
        return $b
    }
    $bUp = & $mkBtn '▲ 위로 (우선)' 8
    $bDn = & $mkBtn '▼ 아래로' 42
    $bAdd = & $mkBtn '폴더 추가…' 90
    $bDrv = & $mkBtn '드라이브 다시 찾기' 124
    $bDel = & $mkBtn '삭제' 158
    $bPat = & $mkBtn '패턴으로 경로 찾기' 206
    $bClr = & $mkBtn '선택 범위 색인 지우기' 254

    $move = {
        param([int]$d)
        & $syncBack
        $i = & $curIndex
        if ($i -lt 0) { return }
        $k = $i + $d
        if ($k -lt 0 -or $k -ge $work.Count) { return }
        $tmp = $work[$i]; $work[$i] = $work[$k]; $work[$k] = $tmp
        & $render $k
    }
    $bUp.Add_Click({ & $move (-1) })
    $bDn.Add_Click({ & $move 1 })

    $bAdd.Add_Click({
            & $syncBack
            $r = Show-FFPathDialog -Title '검색 범위 추가' -Groups (Get-FFGroupNames $work)
            if (-not $r) { return }
            [void]$work.Add(@{ Id = (New-FFScopeId -List $work); Name = $r.Name; Group = $r.Group; Path = $r.Path; Index = [bool]$r.Index; Show = $true; Pattern = ''; Alias = ''; Unc = ''; Orig = '' })
            & $render ($work.Count - 1)
        })

    $bDrv.Add_Click({
            & $syncBack
            $ignore.Clear()
            $n = 0; $dup = 0
            foreach ($d in (Sort-FFDrives (Get-FFDriveMap))) {
                $have = $false; $same = $false
                foreach ($w in $work) {
                    if ((Get-FFRootForm $w.Path) -eq $d.Root) { $have = $true; break }
                    if ($d.Key -and (Test-FFDriveScope $w)) {
                        $wk = Get-FFUncKey ([string]$w.Unc)
                        if (-not $wk) { $wk = Get-FFUncKey (Get-FFCanon $w.Path) }
                        if ($wk -eq $d.Key) { $same = $true; break }
                    }
                }
                if ($have) { continue }
                if ($same) { $dup++; continue }   # 같은 폴더가 다른 문자로 또 연결된 것
                [void]$work.Add(@{ Id = (New-FFScopeId -List $work); Name = $d.Name; Group = '드라이브'; Path = $d.Root; Index = $true; Show = $true; Pattern = ''; Alias = ''; Unc = [string]$d.Unc; Orig = $d.Root })
                $n++
            }
            & $render
            $t = ('새 드라이브 {0}개를 목록 끝에 추가했습니다. 필요하면 위로 올려 우선순위를 정하십시오.' -f $n)
            if ($dup -gt 0) { $t += ("`n(이미 있는 폴더를 다른 문자로 또 연결한 드라이브 {0}개는 넣지 않았습니다)" -f $dup) }
            [void][Windows.Forms.MessageBox]::Show($t, '드라이브 다시 찾기')
        })

    $bDel.Add_Click({
            & $syncBack
            $i = & $curIndex
            if ($i -lt 0) { return }
            $w = $work[$i]
            $r = [Windows.Forms.MessageBox]::Show(('[' + $w.Name + '] 를 목록에서 뺄까요? (폴더 자체는 지워지지 않습니다)'), '삭제', 'YesNo', 'Question')
            if ($r -ne 'Yes') { return }
            if (Test-FFDriveScope $w) {
                $L = Get-FFIgnoreEntry $w
                if ($L -and -not $ignore.Contains($L)) { [void]$ignore.Add($L) }
            }
            $work.RemoveAt($i)
            & $render ([Math]::Min($i, $work.Count - 1))
        })

    $bPat.Add_Click({
            & $syncBack
            $D.Cursor = [Windows.Forms.Cursors]::WaitCursor
            $n = Find-FFPatternPaths $work
            $D.Cursor = [Windows.Forms.Cursors]::Default
            & $render (& $curIndex)
            [void][Windows.Forms.MessageBox]::Show(('경로를 {0}개 찾았습니다. (패턴이 있고 경로가 비었거나 사라진 행만 대상)' -f $n), '패턴으로 경로 찾기')
        })

    $bClr.Add_Click({
            & $syncBack
            $i = & $curIndex
            if ($i -lt 0) { return }
            $w = $work[$i]
            $r = [Windows.Forms.MessageBox]::Show(('[' + $w.Name + '] 의 색인 파일을 지우고 처음부터 다시 만들까요?'), '색인 지우기', 'YesNo', 'Question')
            if ($r -ne 'Yes') { return }
            $j = Get-FFRunning ([string]$w.Id)
            if ($j) { $j.Stop = $true; [void]$j.Wait(5000) }
            Remove-FFIdxFiles ([string]$w.Id)
            & $render $i
        })

    # ---- 아래: 일반 설정 + 확인/취소 ----
    $bottom = New-Object Windows.Forms.Panel
    $bottom.Dock = 'Bottom'; $bottom.Height = 112

    $hint = New-Object Windows.Forms.Label
    $hint.Location = New-Object Drawing.Point(10, 6); $hint.Size = New-Object Drawing.Size(1080, 34)
    $hint.ForeColor = [Drawing.Color]::DimGray
    $hint.Text = '표시: 왼쪽 트리에 보임   ·   색인: 미리 색인해 즉시 검색 (상위 드라이브가 색인되면 하위 팀·경로는 그 색인을 같이 씀)   ·   ' +
    '패턴: 폴더 이름으로 경로를 다시 찾을 때 사용 (예 *부동산금융팀*1팀*)' + "`n" +
    '이름·그룹·경로·패턴은 칸을 클릭해 바로 고칩니다. 순서는 ▲▼ 로 바꾸며, 위에 있을수록 먼저 색인합니다.'

    $mkNum = {
        param([string]$t, [int]$x, [int]$min, [int]$max, [int]$val, [int]$lw)
        $l = New-Object Windows.Forms.Label
        $l.Text = $t; $l.Location = New-Object Drawing.Point($x, 50); $l.Size = New-Object Drawing.Size($lw, 20)
        $n = New-Object Windows.Forms.NumericUpDown
        $n.Location = New-Object Drawing.Point(($x + $lw), 47); $n.Size = New-Object Drawing.Size(56, 24)
        $n.Minimum = $min; $n.Maximum = $max
        $n.Value = [Math]::Min($max, [Math]::Max($min, $val))
        [void]$bottom.Controls.Add($l); [void]$bottom.Controls.Add($n)
        return $n
    }
    $nRef = & $mkNum '갱신 주기(시간, 0=안 함)' 10 0 168 ([int]$global:FFCfg.RefreshHours) 150
    $nBg = & $mkNum '색인 스레드' 230 1 32 ([int]$global:FFCfg.BgThreads) 76
    $nJobs = & $mkNum '동시 색인 수' 376 1 4 ([int]$global:FFCfg.IndexJobs) 84
    $nTh = & $mkNum '실시간 스레드' 530 1 32 ([int]$global:FFCfg.Threads) 86
    $chkAuto = New-Object Windows.Forms.CheckBox
    $chkAuto.Text = '실행 시 자동 색인'; $chkAuto.Checked = [bool]$global:FFCfg.StartupIndex
    $chkAuto.Location = New-Object Drawing.Point(690, 48); $chkAuto.Size = New-Object Drawing.Size(150, 22)

    $lEx = New-Object Windows.Forms.Label
    $lEx.Text = '제외 폴더 이름'; $lEx.Location = New-Object Drawing.Point(10, 82); $lEx.Size = New-Object Drawing.Size(90, 20)
    $tEx = New-Object Windows.Forms.TextBox
    $tEx.Location = New-Object Drawing.Point(100, 79); $tEx.Size = New-Object Drawing.Size(640, 24)
    $tEx.Text = ($global:FFCfg.Exclude -join ', ')

    $bOk = New-Object Windows.Forms.Button
    $bOk.Text = '확인'; $bOk.Location = New-Object Drawing.Point(900, 74); $bOk.Size = New-Object Drawing.Size(90, 30)
    $bOk.Anchor = 'Bottom,Right'
    $bCa = New-Object Windows.Forms.Button
    $bCa.Text = '취소'; $bCa.Location = New-Object Drawing.Point(996, 74); $bCa.Size = New-Object Drawing.Size(90, 30)
    $bCa.Anchor = 'Bottom,Right'; $bCa.DialogResult = 'Cancel'
    $bottom.Controls.AddRange(@($hint, $chkAuto, $lEx, $tEx, $bOk, $bCa))

    $bOk.Add_Click({
            & $syncBack
            foreach ($w in $work) {
                if (-not $w.Name) { [void][Windows.Forms.MessageBox]::Show('이름이 비어 있는 행이 있습니다.', '확인'); return }
            }
            $D.DialogResult = 'OK'
        })

    $D.Controls.Add($grid)
    $D.Controls.Add($side)
    $D.Controls.Add($bottom)
    $D.CancelButton = $bCa
    $D.Add_Shown({ & $render 0 })
    $rr = $D.ShowDialog()

    if ($rr -ne 'OK') { $D.Dispose(); return $false }

    $global:FFScopes.Clear()
    foreach ($w in $work) {
        $g = [string]$w.Group
        if (-not $g) { $g = '기타' }
        # 경로를 직접 고쳤으면 UNC 기록을 비워 저장 시 새 경로 기준으로 다시 기록한다
        $u = [string]$w.Unc
        if ((Get-FFRootForm ([string]$w.Path)) -ne (Get-FFRootForm ([string]$w.Orig))) { $u = '' }
        [void]$global:FFScopes.Add((New-FFScope -Id ([string]$w.Id) -Name ([string]$w.Name) -Group $g -Path ([string]$w.Path) -Index ([bool]$w.Index) `
                    -Show ([bool]$w.Show) -Pattern ([string]$w.Pattern) -Alias ([string]$w.Alias) -Unc $u))
    }
    $global:FFIgnoreDrives.Clear()
    foreach ($x in $ignore) { [void]$global:FFIgnoreDrives.Add([string]$x) }
    $global:FFCfg.RefreshHours = [int]$nRef.Value
    $global:FFCfg.BgThreads = [int]$nBg.Value
    $global:FFCfg.IndexJobs = [int]$nJobs.Value
    $global:FFCfg.Threads = [int]$nTh.Value
    $global:FFCfg.StartupIndex = $chkAuto.Checked
    $global:FFCfg.Exclude = @($tEx.Text -split '[,;]' | ForEach-Object { $_.Trim() } | Where-Object { $_ })
    $D.Dispose()
    Save-FFConfig
    Reset-FFAfterEdit
    return $true
}

# ---------------------------------------------------------------------
# 8-1. 작업 표시줄 (전용 아이콘 · 묶음)
# ---------------------------------------------------------------------
# Taskbar.ps1
# 작업 표시줄에서 PowerShell 묶음과 분리해 전용 아이콘으로 보이게 한다.
# 창 아이콘은 Add-Type 없이도 적용되고, 묶음 분리·고정 시 다시 실행·콘솔 숨김은 Add-Type이 허용될 때만 동작한다.
$script:TBSource = @'
using System;
using System.Runtime.InteropServices;
namespace NeKanTaskbar {
    public static class Shell {
        [DllImport("shell32.dll", CharSet = CharSet.Unicode)]
        static extern int SetCurrentProcessExplicitAppUserModelID(string appID);
        [DllImport("shell32.dll")]
        static extern int SHGetPropertyStoreForWindow(IntPtr hwnd, ref Guid riid, [MarshalAs(UnmanagedType.Interface)] out IPropertyStore store);
        [DllImport("kernel32.dll")]
        static extern IntPtr GetConsoleWindow();
        [DllImport("kernel32.dll")]
        static extern uint GetConsoleProcessList(uint[] list, uint count);
        [DllImport("user32.dll")]
        static extern bool ShowWindow(IntPtr hwnd, int cmd);
        [DllImport("user32.dll")]
        static extern bool DestroyIcon(IntPtr hIcon);

        [ComImport, Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
        interface IPropertyStore {
            [PreserveSig] int GetCount(out uint count);
            [PreserveSig] int GetAt(uint index, out PropertyKey key);
            [PreserveSig] int GetValue(ref PropertyKey key, IntPtr value);
            [PreserveSig] int SetValue(ref PropertyKey key, ref PropVariant value);
            [PreserveSig] int Commit();
        }
        [StructLayout(LayoutKind.Sequential, Pack = 4)]
        struct PropertyKey { public Guid Fmtid; public uint Pid; }
        // PROPVARIANT: 16바이트(x86) / 24바이트(x64). 문자열(VT_LPWSTR)과 빈 값(VT_EMPTY)만 쓴다.
        [StructLayout(LayoutKind.Explicit)]
        struct PropVariant {
            [FieldOffset(0)] public ushort Vt;
            [FieldOffset(8)] public IntPtr Ptr;
            [FieldOffset(16)] public IntPtr Pad;
        }
        static readonly Guid AppModel = new Guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3");
        static readonly Guid StoreIid = new Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99");

        public static bool SetProcessId(string id) {
            try { return SetCurrentProcessExplicitAppUserModelID(id) == 0; } catch { return false; }
        }

        // pid 5 = AppUserModel.ID, 2 = RelaunchCommand, 4 = RelaunchDisplayNameResource, 3 = RelaunchIconResource.
        // 값이 null이면 그 속성을 지운다. 창을 닫기 전에 모두 null로 다시 불러 정리한다.
        public static bool SetWindow(IntPtr hwnd, string id, string command, string name, string icon) {
            IPropertyStore store = null;
            try {
                Guid iid = StoreIid;
                if (SHGetPropertyStoreForWindow(hwnd, ref iid, out store) != 0 || store == null) return false;
                bool relaunch = !string.IsNullOrEmpty(command) && !string.IsNullOrEmpty(name);
                Set(store, 5, id);
                Set(store, 2, relaunch ? command : null);
                Set(store, 4, relaunch ? name : null);
                Set(store, 3, relaunch ? icon : null);
                return store.Commit() == 0;
            } catch { return false; }
            finally { if (store != null) Marshal.ReleaseComObject(store); }
        }

        static void Set(IPropertyStore store, uint pid, string value) {
            PropertyKey key = new PropertyKey();
            key.Fmtid = AppModel;
            key.Pid = pid;
            PropVariant v = new PropVariant();
            if (!string.IsNullOrEmpty(value)) { v.Vt = 31; v.Ptr = Marshal.StringToCoTaskMemUni(value); }
            try { store.SetValue(ref key, ref v); }
            finally { if (v.Ptr != IntPtr.Zero) Marshal.FreeCoTaskMem(v.Ptr); }
        }

        // 이 프로세스만 쓰는 콘솔 창(바로 가기로 실행한 경우)만 숨긴다. 터미널에서 실행했다면 손대지 않는다.
        public static bool HideOwnConsole() {
            try {
                IntPtr h = GetConsoleWindow();
                if (h == IntPtr.Zero) return false;
                uint[] list = new uint[4];
                if (GetConsoleProcessList(list, 4) != 1) return false;
                return ShowWindow(h, 0);
            } catch { return false; }
        }

        public static System.Drawing.Icon ToIcon(System.Drawing.Bitmap bmp) {
            IntPtr h = bmp.GetHicon();
            try {
                using (System.Drawing.Icon tmp = System.Drawing.Icon.FromHandle(h)) { return (System.Drawing.Icon)tmp.Clone(); }
            } finally { DestroyIcon(h); }
        }
    }
}
~'@

function Initialize-TBShell {
    $known = Get-Variable -Name TBReady -Scope Script -ValueOnly -ErrorAction Ignore
    if ($null -ne $known) { return $known }
    $script:TBReady = $false
    try {
        # ISE 등 다른 프로그램 안에서 실행하면 그 프로그램의 작업 표시줄 묶음을 바꾸지 않는다.
        $name = [Diagnostics.Process]::GetCurrentProcess().ProcessName
        if ($name -ne 'powershell' -and $name -ne 'pwsh') { return $false }
        if (!('NeKanTaskbar.Shell' -as [type])) {
            Add-Type -ReferencedAssemblies System.Drawing -TypeDefinition $script:TBSource -ErrorAction Stop
        }
        $script:TBReady = $true
    } catch { $script:TBReady = $false }
    return $script:TBReady
}

function New-TBIconBitmap([string]$Kind, [int]$Size) {
    $bmp = [Drawing.Bitmap]::new($Size, $Size)
    $g = [Drawing.Graphics]::FromImage($bmp)
    try {
        $g.SmoothingMode = [Drawing.Drawing2D.SmoothingMode]::AntiAlias
        $u = $Size / 16.0
        $r = 3.0 * $u
        $x = 0.5 * $u
        $w = $Size - 1.0 * $u
        $path = [Drawing.Drawing2D.GraphicsPath]::new()
        $path.AddArc([float]$x, [float]$x, [float](2 * $r), [float](2 * $r), 180, 90)
        $path.AddArc([float]($x + $w - 2 * $r), [float]$x, [float](2 * $r), [float](2 * $r), 270, 90)
        $path.AddArc([float]($x + $w - 2 * $r), [float]($x + $w - 2 * $r), [float](2 * $r), [float](2 * $r), 0, 90)
        $path.AddArc([float]$x, [float]($x + $w - 2 * $r), [float](2 * $r), [float](2 * $r), 90, 90)
        $path.CloseFigure()
        $back = if ($Kind -eq 'FindAll') { [Drawing.Color]::FromArgb(31, 94, 168) } else { [Drawing.Color]::FromArgb(24, 47, 72) }
        $brush = [Drawing.SolidBrush]::new($back)
        try { $g.FillPath($brush, $path) } finally { $brush.Dispose(); $path.Dispose() }
        if ($Kind -eq 'FindAll') {
            # 돋보기
            $pen = [Drawing.Pen]::new([Drawing.Color]::White, [float](1.6 * $u))
            try {
                $g.DrawEllipse($pen, [float](3.0 * $u), [float](3.0 * $u), [float](7.0 * $u), [float](7.0 * $u))
                $pen.Width = [float](2.2 * $u)
                $pen.StartCap = [Drawing.Drawing2D.LineCap]::Round
                $pen.EndCap = [Drawing.Drawing2D.LineCap]::Round
                $g.DrawLine($pen, [float](9.3 * $u), [float](9.3 * $u), [float](12.8 * $u), [float](12.8 * $u))
            } finally { $pen.Dispose() }
        } else {
            # 네 칸 창. 왼쪽 위 칸은 활성 칸 색
            $m = 2.5 * $u
            $gap = 1.0 * $u
            $p = ($Size - 2 * $m - $gap) / 2
            foreach ($i in 0..3) {
                $px = $m + ($i % 2) * ($p + $gap)
                $py = $m + [Math]::Floor($i / 2) * ($p + $gap)
                $c = if ($i -eq 0) { [Drawing.Color]::FromArgb(0, 170, 160) } else { [Drawing.Color]::FromArgb(238, 244, 249) }
                $b = [Drawing.SolidBrush]::new($c)
                try { $g.FillRectangle($b, [float]$px, [float]$py, [float]$p, [float]$p) } finally { $b.Dispose() }
            }
        }
    } finally { $g.Dispose() }
    return $bmp
}

# PNG 이미지를 담은 .ico 파일 내용 (Windows Vista 이후 셸이 읽는 형식)
function Get-TBIconBytes([string]$Kind) {
    $sizes = @(16, 24, 32, 48, 256)
    $pngs = @(foreach ($s in $sizes) {
        $bmp = New-TBIconBitmap $Kind $s
        $ms = [IO.MemoryStream]::new()
        try { $bmp.Save($ms, [Drawing.Imaging.ImageFormat]::Png); , $ms.ToArray() } finally { $ms.Dispose(); $bmp.Dispose() }
    })
    $out = [IO.MemoryStream]::new()
    $bw = [IO.BinaryWriter]::new($out)
    try {
        $bw.Write([uint16]0); $bw.Write([uint16]1); $bw.Write([uint16]$sizes.Count)
        $offset = 6 + 16 * $sizes.Count
        for ($i = 0; $i -lt $sizes.Count; $i++) {
            $s = $sizes[$i]
            $len = $pngs[$i].Length
            $bw.Write([byte]($s % 256)); $bw.Write([byte]($s % 256)); $bw.Write([byte]0); $bw.Write([byte]0)
            $bw.Write([uint16]1); $bw.Write([uint16]32); $bw.Write([uint32]$len); $bw.Write([uint32]$offset)
            $offset += $len
        }
        foreach ($png in $pngs) { $bw.Write([byte[]]$png) }
        $bw.Flush()
        return , $out.ToArray()
    } finally { $bw.Dispose() }
}

# 아이콘 파일은 내용이 바뀌었을 때만 다시 쓴다. 쓸 수 없으면 $null (아이콘 없이 진행)
function Save-TBIconFile([string]$Kind, [string]$Path) {
    if ([string]::IsNullOrWhiteSpace($Path)) { return $null }
    try {
        $bytes = Get-TBIconBytes $Kind
        [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($Path))
        if ([IO.File]::Exists($Path)) {
            $old = [IO.File]::ReadAllBytes($Path)
            if ([Convert]::ToBase64String($old) -eq [Convert]::ToBase64String($bytes)) { return $Path }
        }
        [IO.File]::WriteAllBytes($Path, $bytes)
        return $Path
    } catch { return $null }
}

# 바로 가기에서 -File/-Command로 실행했고 -NoExit가 없으면, 창을 닫을 때 프로세스도 끝난다.
function Test-TBOneShot([string]$CommandLine) {
    return ($CommandLine -match '(?i)\s"?-(file|f|command|c)"?\s') -and ($CommandLine -notmatch '(?i)\s"?-noe(xit)?"?(\s|$)')
}

# 창을 띄우기 전에(ShowDialog 전) 부른다.
# Command를 비우면 현재 명령줄(-File/-Command 실행일 때만)을 고정 시 다시 실행 명령으로 쓴다.
function Enable-TBTaskbar($Form, [string]$Id, [string]$Kind, [string]$Name, [string]$IconPath, [string]$Command) {
    $shell = Initialize-TBShell
    try {
        $bmp = New-TBIconBitmap $Kind 32
        try {
            if ($shell) { $Form.Icon = [NeKanTaskbar.Shell]::ToIcon($bmp) }
            else { $Form.Icon = [Drawing.Icon]::FromHandle($bmp.GetHicon()) }
        } finally { $bmp.Dispose() }
    } catch { }
    if (!$shell) { return $false }
    [void][NeKanTaskbar.Shell]::SetProcessId($Id)
    $cmd = [Environment]::CommandLine
    $oneShot = Test-TBOneShot $cmd
    $script:TBWindow = [pscustomobject]@{
        Id = $Id
        Command = $(if ($Command) { $Command } elseif ($cmd -match '(?i)\s"?-(file|f|command|c)"?\s') { $cmd } else { $null })
        Name = $Name
        Icon = $(if ($IconPath) { "$IconPath,0" } else { $null })
        HideConsole = $oneShot
    }
    $Form.add_HandleCreated({
        try { $w = $script:TBWindow; [void][NeKanTaskbar.Shell]::SetWindow($this.Handle, $w.Id, $w.Command, $w.Name, $w.Icon) } catch { }
    })
    $Form.add_Shown({
        try { if ($script:TBWindow.HideConsole) { [void][NeKanTaskbar.Shell]::HideOwnConsole() } } catch { }
    })
    $Form.add_FormClosed({
        try { [void][NeKanTaskbar.Shell]::SetWindow($this.Handle, $null, $null, $null, $null) } catch { }
    })
    if ($Form.IsHandleCreated) {
        $w = $script:TBWindow
        [void][NeKanTaskbar.Shell]::SetWindow($Form.Handle, $w.Id, $w.Command, $w.Name, $w.Icon)
    }
    return $true
}

# ---------------------------------------------------------------------
# 8.5 네칸 연동 (요청 파일: %LOCALAPPDATA%\NeKan\link\)
# ---------------------------------------------------------------------
function Get-FFLinkDir {
    if ($global:FFLinkDirOverride) { return [string]$global:FFLinkDirOverride }
    if (-not $env:LOCALAPPDATA) { return $null }
    return [IO.Path]::Combine($env:LOCALAPPDATA, 'NeKan', 'link')
}

function Write-FFLinkFile([string]$Name, [hashtable]$Data) {
    try {
        $dir = Get-FFLinkDir
        if (-not $dir) { return $false }
        if (-not (Test-Path -LiteralPath $dir)) { [void](New-Item -ItemType Directory -Path $dir -Force) }
        $Data.time = [datetime]::UtcNow.ToString('o')
        $json = $Data | ConvertTo-Json -Compress
        $target = [IO.Path]::Combine($dir, $Name)
        $tmp = $target + '.tmp'
        [IO.File]::WriteAllText($tmp, $json, (New-Object Text.UTF8Encoding($false)))
        if ([IO.File]::Exists($target)) { [IO.File]::Delete($target) }
        [IO.File]::Move($tmp, $target)
        return $true
    } catch { return $false }
}

function Read-FFLinkFile([string]$Name) {
    try {
        $dir = Get-FFLinkDir
        if (-not $dir) { return $null }
        $target = [IO.Path]::Combine($dir, $Name)
        if (-not [IO.File]::Exists($target)) { return $null }
        $text = [IO.File]::ReadAllText($target)
        try { [IO.File]::Delete($target) } catch { }
        $o = $text | ConvertFrom-Json
        if (-not $o -or -not $o.time) { return $null }
        $t = if ($o.time -is [datetime]) { $o.time.ToUniversalTime() } else { [datetime]::Parse([string]$o.time, [Globalization.CultureInfo]::InvariantCulture, [Globalization.DateTimeStyles]::RoundtripKind).ToUniversalTime() }
        if (([datetime]::UtcNow - $t).TotalSeconds -gt 60) { return $null }
        return $o
    } catch { return $null }
}

function Test-FFNeKanRunning {
    try {
        $sid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
        $m = $null
        if ([Threading.Mutex]::TryOpenExisting("Local\NeKan-$sid", [ref]$m)) { $m.Dispose(); return $true }
        return $false
    } catch { return $false }
}

function Send-FFToNeKan([string]$Path, [bool]$IsDir) {
    $ok = Write-FFLinkFile 'to-nekan.json' @{ path = $Path; isDir = $IsDir }
    try { Add-Type -AssemblyName Microsoft.VisualBasic; [void][Microsoft.VisualBasic.Interaction]::AppActivate('네칸 NeKan') } catch { }
    return $ok
}

# 이 프로세스가 'FindAll 창 하나만' 잠금을 쥐고 있으면 $true. 처음이면 잠금을 만든다.
function Enter-FFSingle {
    if ($global:FFGuiLock) { return $true }
    try {
        $sid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
        $created = $false
        $m = New-Object Threading.Mutex($false, "Local\NeKan.FindAll-$sid", [ref]$created)
        if (-not $created) { $m.Dispose(); return $false }
        $global:FFGuiLock = $m
        return $true
    } catch { return $true }   # 잠금을 못 만들면 막지 않고 예전처럼 실행
}
function Exit-FFSingle {
    if ($global:FFGuiLock) { try { $global:FFGuiLock.Dispose() } catch { } }
    $global:FFGuiLock = $null
}
function Show-FFExisting {
    try { Add-Type -AssemblyName Microsoft.VisualBasic; [Microsoft.VisualBasic.Interaction]::AppActivate('findall vF9') } catch { }
    Write-Host 'FindAll 창이 이미 열려 있어 그 창을 앞으로 가져왔습니다.' -ForegroundColor Yellow
}

# ---------------------------------------------------------------------
# 9. GUI
# ---------------------------------------------------------------------
function ffgui {
    if ([System.Threading.Thread]::CurrentThread.GetApartmentState() -ne 'STA') {
        Write-Warning 'STA 모드가 아니어서 창을 열 수 없습니다. Windows PowerShell(파란 창) 또는 ISE 에서 실행하십시오.'
        return
    }
    if (-not (Enter-FFSingle)) { Show-FFExisting; return }
    Add-Type -AssemblyName System.Windows.Forms
    Add-Type -AssemblyName System.Drawing
    [System.Windows.Forms.Application]::EnableVisualStyles()

    $F = New-Object Windows.Forms.Form
    $F.Text = 'findall vF9.4 - 파일 탐색기'
    $F.Size = New-Object Drawing.Size(1200, 760)
    $F.StartPosition = 'CenterScreen'
    $F.MinimumSize = New-Object Drawing.Size(940, 520)
    $font = New-Object Drawing.Font('맑은 고딕', 9)
    $F.Font = $font

    # ---- 상단 ----
    $top = New-Object Windows.Forms.Panel
    $top.Dock = 'Top'; $top.Height = 108

    $txtQ = New-Object Windows.Forms.TextBox
    $txtQ.Location = New-Object Drawing.Point(10, 12)
    $txtQ.Size = New-Object Drawing.Size(790, 28)
    $txtQ.Font = New-Object Drawing.Font('맑은 고딕', 12)
    $txtQ.Anchor = 'Top,Left,Right'

    $lbP = New-Object Windows.Forms.Label
    $lbP.Text = '경로'; $lbP.Location = New-Object Drawing.Point(12, 49); $lbP.Size = New-Object Drawing.Size(34, 20)

    $cmbP = New-Object Windows.Forms.ComboBox
    $cmbP.DropDownStyle = 'DropDown'
    $cmbP.Location = New-Object Drawing.Point(48, 45); $cmbP.Size = New-Object Drawing.Size(752, 24)
    $cmbP.Anchor = 'Top,Left,Right'

    $btnPick = New-Object Windows.Forms.Button
    $btnPick.Text = '폴더 선택'; $btnPick.Location = New-Object Drawing.Point(808, 44)
    $btnPick.Size = New-Object Drawing.Size(80, 26); $btnPick.Anchor = 'Top,Right'

    $btnClr = New-Object Windows.Forms.Button
    $btnClr.Text = '지우기'; $btnClr.Location = New-Object Drawing.Point(894, 44)
    $btnClr.Size = New-Object Drawing.Size(70, 26); $btnClr.Anchor = 'Top,Right'

    $btnFav = New-Object Windows.Forms.Button
    $btnFav.Text = '범위로 저장'; $btnFav.Location = New-Object Drawing.Point(970, 44)
    $btnFav.Size = New-Object Drawing.Size(90, 26); $btnFav.Anchor = 'Top,Right'

    $btnGo = New-Object Windows.Forms.Button
    $btnGo.Text = '검색'; $btnGo.Location = New-Object Drawing.Point(808, 11)
    $btnGo.Size = New-Object Drawing.Size(80, 30); $btnGo.Anchor = 'Top,Right'

    $btnStop = New-Object Windows.Forms.Button
    $btnStop.Text = '중지'; $btnStop.Location = New-Object Drawing.Point(894, 11)
    $btnStop.Size = New-Object Drawing.Size(70, 30); $btnStop.Anchor = 'Top,Right'; $btnStop.Enabled = $false

    $btnCsv = New-Object Windows.Forms.Button
    $btnCsv.Text = '내보내기'; $btnCsv.Location = New-Object Drawing.Point(970, 11)
    $btnCsv.Size = New-Object Drawing.Size(90, 30); $btnCsv.Anchor = 'Top,Right'

    $chkF = New-Object Windows.Forms.CheckBox
    $chkF.Text = '파일'; $chkF.Checked = $true
    $chkF.Location = New-Object Drawing.Point(12, 78); $chkF.Size = New-Object Drawing.Size(58, 24)

    $chkD = New-Object Windows.Forms.CheckBox
    $chkD.Text = '폴더'; $chkD.Checked = $true
    $chkD.Location = New-Object Drawing.Point(72, 78); $chkD.Size = New-Object Drawing.Size(58, 24)

    $lbE = New-Object Windows.Forms.Label
    $lbE.Text = '확장자'; $lbE.Location = New-Object Drawing.Point(140, 81); $lbE.Size = New-Object Drawing.Size(44, 20)
    $cmbE = New-Object Windows.Forms.ComboBox
    $cmbE.DropDownStyle = 'DropDownList'
    $cmbE.Location = New-Object Drawing.Point(186, 77); $cmbE.Size = New-Object Drawing.Size(110, 24)
    [void]$cmbE.Items.AddRange(@('전체', '엑셀', 'PDF', '한글', '워드', 'PPT'))
    $cmbE.SelectedIndex = 0

    $lbM = New-Object Windows.Forms.Label
    $lbM.Text = '최대'; $lbM.Location = New-Object Drawing.Point(308, 81); $lbM.Size = New-Object Drawing.Size(32, 20)
    $cmbM = New-Object Windows.Forms.ComboBox
    $cmbM.DropDownStyle = 'DropDownList'
    $cmbM.Location = New-Object Drawing.Point(342, 77); $cmbM.Size = New-Object Drawing.Size(90, 24)
    [void]$cmbM.Items.AddRange(@('100', '300', '1000', '5000', '제한없음'))
    $cmbM.SelectedIndex = 1

    $lbD = New-Object Windows.Forms.Label
    $lbD.Text = '기간'; $lbD.Location = New-Object Drawing.Point(444, 81); $lbD.Size = New-Object Drawing.Size(32, 20)
    $cmbD = New-Object Windows.Forms.ComboBox
    $cmbD.DropDownStyle = 'DropDownList'
    $cmbD.Location = New-Object Drawing.Point(478, 77); $cmbD.Size = New-Object Drawing.Size(100, 24)
    [void]$cmbD.Items.AddRange(@('전체', '1주', '1개월', '6개월', '1년'))
    $cmbD.SelectedIndex = 0

    $rbAuto = New-Object Windows.Forms.RadioButton
    $rbAuto.Text = '자동'; $rbAuto.Checked = $true
    $rbAuto.Location = New-Object Drawing.Point(596, 78); $rbAuto.Size = New-Object Drawing.Size(58, 24)
    $rbIdx = New-Object Windows.Forms.RadioButton
    $rbIdx.Text = '색인'
    $rbIdx.Location = New-Object Drawing.Point(654, 78); $rbIdx.Size = New-Object Drawing.Size(58, 24)
    $rbLive = New-Object Windows.Forms.RadioButton
    $rbLive.Text = '실시간'
    $rbLive.Location = New-Object Drawing.Point(712, 78); $rbLive.Size = New-Object Drawing.Size(70, 24)

    $tip = New-Object Windows.Forms.ToolTip
    $tip.SetToolTip($rbAuto, '색인이 있는 범위는 색인으로 즉시, 없는 범위는 실시간으로 이어서 찾습니다.')
    $tip.SetToolTip($rbIdx, '색인이 있는 범위만 찾습니다. (가장 빠름)')
    $tip.SetToolTip($rbLive, '색인을 쓰지 않고 폴더를 직접 뒤집니다. (가장 최신, 느림)')

    $top.Controls.AddRange(@($txtQ, $btnGo, $btnStop, $btnCsv, $lbP, $cmbP, $btnPick, $btnClr, $btnFav, $chkF, $chkD, $lbE, $cmbE, $lbM, $cmbM, $lbD, $cmbD, $rbAuto, $rbIdx, $rbLive))

    # ---- 좌측: 검색 범위 ----
    $left = New-Object Windows.Forms.Panel
    $left.Dock = 'Left'; $left.Width = 270

    $tree = New-Object Windows.Forms.TreeView
    $tree.CheckBoxes = $true; $tree.Dock = 'Fill'; $tree.HideSelection = $false; $tree.ShowNodeToolTips = $true

    $lbScope = New-Object Windows.Forms.Label
    $lbScope.Text = '  검색 범위'; $lbScope.Dock = 'Top'; $lbScope.Height = 22
    $lbScope.TextAlign = 'MiddleLeft'; $lbScope.Font = New-Object Drawing.Font('맑은 고딕', 9, [Drawing.FontStyle]::Bold)

    $scopeBtns = New-Object Windows.Forms.Panel
    $scopeBtns.Dock = 'Bottom'; $scopeBtns.Height = 96

    $btnAll = New-Object Windows.Forms.Button
    $btnAll.Text = '전체'; $btnAll.Location = New-Object Drawing.Point(6, 4); $btnAll.Size = New-Object Drawing.Size(64, 26)
    $btnNone = New-Object Windows.Forms.Button
    $btnNone.Text = '해제'; $btnNone.Location = New-Object Drawing.Point(76, 4); $btnNone.Size = New-Object Drawing.Size(64, 26)
    $btnIdx = New-Object Windows.Forms.Button
    $btnIdx.Text = '색인 갱신'; $btnIdx.Location = New-Object Drawing.Point(146, 4); $btnIdx.Size = New-Object Drawing.Size(86, 26)
    $btnFavAdd = New-Object Windows.Forms.Button
    $btnFavAdd.Text = '경로 추가'; $btnFavAdd.Location = New-Object Drawing.Point(6, 34); $btnFavAdd.Size = New-Object Drawing.Size(110, 26)
    $btnFavDel = New-Object Windows.Forms.Button
    $btnFavDel.Text = '경로 삭제'; $btnFavDel.Location = New-Object Drawing.Point(122, 34); $btnFavDel.Size = New-Object Drawing.Size(110, 26)
    $btnSet = New-Object Windows.Forms.Button
    $btnSet.Text = '범위 설정 (이름·우선순위·색인)…'; $btnSet.Location = New-Object Drawing.Point(6, 64); $btnSet.Size = New-Object Drawing.Size(226, 26)
    $scopeBtns.Controls.AddRange(@($btnAll, $btnNone, $btnIdx, $btnFavAdd, $btnFavDel, $btnSet))

    $left.Controls.Add($tree)
    $left.Controls.Add($scopeBtns)
    $left.Controls.Add($lbScope)

    # ---- 중앙: 결과 ----
    $center = New-Object Windows.Forms.Panel
    $center.Dock = 'Fill'

    $filPanel = New-Object Windows.Forms.Panel
    $filPanel.Dock = 'Top'; $filPanel.Height = 26
    $lbFil = New-Object Windows.Forms.Label
    $lbFil.Text = '결과 내 필터'; $lbFil.Dock = 'Left'; $lbFil.Width = 76; $lbFil.TextAlign = 'MiddleLeft'
    $txtFil = New-Object Windows.Forms.TextBox
    $txtFil.Dock = 'Fill'; $txtFil.Text = ''
    $filPanel.Controls.Add($txtFil)
    $filPanel.Controls.Add($lbFil)

    $lv = New-Object Windows.Forms.ListView
    $lv.View = 'Details'; $lv.FullRowSelect = $true; $lv.GridLines = $true; $lv.Dock = 'Fill'
    [void]$lv.Columns.Add('이름', 300)
    [void]$lv.Columns.Add('수정일', 120)
    [void]$lv.Columns.Add('만든 날짜', 120)
    [void]$lv.Columns.Add('KB', 70)
    [void]$lv.Columns.Add('경로', 360)

    $center.Controls.Add($lv)
    $center.Controls.Add($filPanel)

    # ---- 하단: 메시지 | 검색 수준 | 색인 진행 ----
    $bar = New-Object Windows.Forms.StatusStrip
    $bar.ShowItemToolTips = $true
    $st1 = New-Object Windows.Forms.ToolStripStatusLabel
    $st1.Spring = $true; $st1.TextAlign = 'MiddleLeft'
    $st3 = New-Object Windows.Forms.ToolStripStatusLabel
    $st3.BorderSides = 'Left'; $st3.BorderStyle = 'Etched'
    $st3.IsLink = $true
    $st2 = New-Object Windows.Forms.ToolStripStatusLabel
    $st2.BorderSides = 'Left'; $st2.BorderStyle = 'Etched'
    [void]$bar.Items.Add($st1)
    [void]$bar.Items.Add($st3)
    [void]$bar.Items.Add($st2)

    # vF8: 왼쪽 패널과 결과 목록 사이 경계선 (끌어서 너비 조절)
    $split = New-Object Windows.Forms.Splitter
    $split.Dock = 'Left'; $split.Width = 5; $split.MinSize = 180; $split.MinExtra = 400

    $F.Controls.Add($center)
    $F.Controls.Add($split)
    $F.Controls.Add($left)
    $F.Controls.Add($top)
    $F.Controls.Add($bar)

    # ---- 상태 ----
    $S = @{
        Scan = $null; Rows = (New-Object System.Collections.ArrayList)
        SortCol = -1; SortDesc = $true; Busy = $false; Guard = $false
        Note = ''; Msg = ''; Tick = 0; Asked = @{}
        IdxCount = 0; IdxMs = 0; LiveMsg = ''; CovText = ''; Live = $false
        Pump = { [System.Windows.Forms.Application]::DoEvents() }
        # vF8 트리
        SelNodes = (New-Object System.Collections.ArrayList)   # 체크된 노드 (화면 순서)
        SelKeys = (New-Object System.Collections.ArrayList)    # 그 노드의 범위 Id 또는 폴더 경로
        Dirty = $true                                          # 체크가 바뀌어 다시 모아야 함
        Marked = (New-Object System.Collections.ArrayList)     # 파란색으로 표시한 상위 노드
        DirLoads = (New-Object System.Collections.ArrayList)   # 하위 폴더를 읽는 중인 작업
        Partial = (New-Object System.Collections.ArrayList)    # 체크한 경로만 보여 주는(전체를 아직 읽지 않은) 노드
        NoLoad = $false; Helper = $false; Proto = $null
    }

    # ---- 트리 ----
    # 노드 종류는 Name 에 적는다.
    #   G = 그룹 / S = 검색 범위 (Tag = 범위 Id) / D = 하위 폴더 (Tag = 전체 경로) / P = 자리표시 ("… 나머지 폴더 보기")
    # 하위 폴더는 펼칠 때 그 한 단계만 읽는다. 아직 다 읽지 않은 노드는 자식으로 자리표시(P)를 하나 갖는다.
    $S.Helper = [bool](Initialize-FFTreeHelper)
    $phText = '… 나머지 폴더 보기'
    $protoPh = New-Object Windows.Forms.TreeNode
    $protoPh.Text = $phText
    $protoPh.Name = 'P'
    $protoPh.ForeColor = [Drawing.Color]::Gray
    $S.Proto = New-Object Windows.Forms.TreeNode
    $S.Proto.Name = 'D'
    [void]$S.Proto.Nodes.Add($protoPh)

    $newPh = { return $protoPh.Clone() }

    # 하위 폴더 노드 (자리표시 하나를 품은 채로 만든다 → (+) 가 보인다)
    #   바로가기 노드도 같은 종류(D)이고 Tag 에 원래 폴더 경로를 담는다. ImageKey = 'L' 로 구분한다.
    #   대상에 접근할 수 없는 바로가기는 Tag 가 비어 있다 (펼치기·체크 불가).
    $linkMark = '↗ '
    $brokenMark = '  (연결 안 됨)'
    $newDir = {
        param([string]$Label, [string]$Full)
        $c = $S.Proto.Clone()
        $c.Text = $Label
        $c.Tag = $Full
        $c.ToolTipText = $Full
        return $c
    }

    $isLink = { param($n) return ([string]$n.ImageKey -eq 'L') }

    # 저장·비교에 쓰는 이름: 폴더는 폴더 이름, 바로가기는 표시 기호를 뺀 바로가기 이름
    $segName = {
        param($n)
        $t = [string]$n.Text
        if ([string]$n.ImageKey -ne 'L') { return $t }
        if ($t.StartsWith($linkMark)) { $t = $t.Substring($linkMark.Length) }
        if ($t.EndsWith($brokenMark)) { $t = $t.Substring(0, $t.Length - $brokenMark.Length) }
        return $t
    }

    # 바로가기 노드 ($Item = FindAll9.LinkItem). 폴더를 가리키면 펼칠 수 있는 노드, 아니면 회색 "(연결 안 됨)"
    $newLink = {
        param($Item)
        if ([int]$Item.Kind -eq 1) {
            $c = $S.Proto.Clone()
            $c.Text = $linkMark + [string]$Item.Name
            $c.Tag = [string]$Item.Target
            $c.ToolTipText = ('바로가기 → ' + [string]$Item.Target)
        }
        else {
            $c = New-Object Windows.Forms.TreeNode
            $c.Name = 'D'
            $c.Text = $linkMark + [string]$Item.Name + $brokenMark
            $c.Tag = $null
            $c.ForeColor = [Drawing.Color]::Gray
            $c.ToolTipText = ('바로가기 → ' + [string]$Item.Target + "`n대상 폴더에 접근할 수 없습니다 (우클릭 → 하위 폴더 새로 고침으로 다시 확인)")
        }
        $c.ImageKey = 'L'
        return $c
    }

    $getPh = {
        param($n)
        foreach ($c in $n.Nodes) { if ([string]$c.Name -eq 'P') { return $c } }
        return $null
    }

    # 노드가 가리키는 폴더 경로 (그룹·자리표시는 빈 문자열)
    $nodePath = {
        param($n)
        if (-not $n) { return '' }
        $k = [string]$n.Name
        if ($k -eq 'D') { return [string]$n.Tag }
        if ($k -eq 'S') {
            $sc = Get-FFScope ([string]$n.Tag)
            if ($sc -and $sc.Path) { return (Get-FFRootForm $sc.Path) }
        }
        return ''
    }

    $nodeLabel = {
        param($n)
        if ([string]$n.Name -eq 'S') { return (Get-FFName ([string]$n.Tag)) }
        return [string]$n.Text
    }

    $cmpName = {
        param([string]$x, [string]$y)
        if ($S.Helper) { return [FindAll9.DirList]::Compare($x, $y) }
        return [string]::Compare($x, $y, [StringComparison]::CurrentCultureIgnoreCase)
    }

    # 하위 폴더 노드를 이름 순서에 맞는 자리에 끼워 넣는다 (자리표시는 항상 맨 끝)
    $insertDir = {
        param($parentNode, $node)
        $lk = & $isLink $node
        $nm = & $segName $node
        $at = $parentNode.Nodes.Count
        for ($i = 0; $i -lt $parentNode.Nodes.Count; $i++) {
            $c = $parentNode.Nodes[$i]
            if ([string]$c.Name -eq 'P') { $at = $i; break }
            $cl = & $isLink $c
            if (-not $lk -and $cl) { $at = $i; break }     # 폴더는 바로가기들보다 앞
            if ($lk -and -not $cl) { continue }            # 바로가기는 폴더들 뒤
            if ((& $cmpName $nm (& $segName $c)) -lt 0) { $at = $i; break }
        }
        $parentNode.Nodes.Insert($at, $node)
    }

    # 체크된 노드를 화면 순서대로 모은다. 체크가 바뀐 뒤 처음 필요할 때만 다시 계산한다.
    $scanSel = {
        $S.SelNodes.Clear()
        $S.SelKeys.Clear()
        $stack = New-Object System.Collections.Stack
        for ($gi = $tree.Nodes.Count - 1; $gi -ge 0; $gi--) {
            $g = $tree.Nodes[$gi]
            for ($i = $g.Nodes.Count - 1; $i -ge 0; $i--) { $stack.Push($g.Nodes[$i]) }
        }
        while ($stack.Count -gt 0) {
            $n = $stack.Pop()
            if ([string]$n.Name -eq 'P') { continue }
            if ($n.Checked -and $n.Tag) { [void]$S.SelNodes.Add($n); [void]$S.SelKeys.Add([string]$n.Tag) }
            for ($i = $n.Nodes.Count - 1; $i -ge 0; $i--) { $stack.Push($n.Nodes[$i]) }
        }
        $S.Dirty = $false
    }

    # 검색 대상: 체크된 범위의 Id + 체크된 하위 폴더의 전체 경로
    $getKeys = {
        if ($S.Dirty) { & $scanSel }
        return $S.SelKeys.ToArray()
    }

    # 저장용 체크 상태: 범위 Id 목록 + 하위 폴더 목록 ("범위Id|범위 기준 상대경로" - 드라이브 문자가 바뀌어도 따라가도록)
    $getState = {
        if ($S.Dirty) { & $scanSel }
        $ids = @()
        $dirs = @()
        foreach ($n in $S.SelNodes) {
            if ([string]$n.Name -eq 'S') { $ids += [string]$n.Tag; continue }
            $segs = @()
            $a = $n
            while ($a -and [string]$a.Name -eq 'D') {
                $sg = & $segName $a
                if (& $isLink $a) { $sg += '.lnk' }
                $segs = @($sg) + $segs
                $a = $a.Parent
            }
            if (-not $a -or [string]$a.Name -ne 'S' -or $segs.Count -eq 0) { continue }
            $dirs += ([string]$a.Tag + '|' + ($segs -join '\'))
        }
        return @{ Ids = $ids; Dirs = $dirs }
    }

    $uncheckBelow = {
        param($n)
        $stack = New-Object System.Collections.Stack
        foreach ($c in $n.Nodes) { $stack.Push($c) }
        while ($stack.Count -gt 0) {
            $x = $stack.Pop()
            if ($x.Checked) { $x.Checked = $false }
            foreach ($c in $x.Nodes) { $stack.Push($c) }
        }
    }

    $uncheckAll = {
        foreach ($g in $tree.Nodes) {
            if ($g.Checked) { $g.Checked = $false }
            foreach ($n in $g.Nodes) {
                if ($n.Checked) { $n.Checked = $false }
                & $uncheckBelow $n
            }
        }
    }

    # 그룹의 체크 = 그 그룹의 범위가 모두 체크됨
    $syncGroups = {
        foreach ($g in $tree.Nodes) {
            $allOn = $g.Nodes.Count -gt 0
            foreach ($n in $g.Nodes) { if (-not $n.Checked) { $allOn = $false; break } }
            if ($g.Checked -ne $allOn) { $g.Checked = $allOn }
        }
    }

    # 안쪽에 체크된 항목이 있는 상위 노드를 파란색으로 표시하고, 머리글에 선택 개수를 보여 준다.
    $markSel = {
        if ($S.Dirty) { & $scanSel }
        foreach ($n in $S.Marked) { $n.ForeColor = [Drawing.Color]::Empty }
        $S.Marked.Clear()
        $nd = 0
        $lines = @()
        foreach ($n in $S.SelNodes) {
            if ([string]$n.Name -eq 'D') { $nd++ }
            if ($lines.Count -lt 25) {
                if ([string]$n.Name -eq 'S') { $lines += (Get-FFName ([string]$n.Tag)) } else { $lines += [string]$n.Tag }
            }
            $p = $n.Parent
            while ($p) {
                if (-not $p.Checked -and -not $S.Marked.Contains($p)) {
                    $p.ForeColor = [Drawing.Color]::RoyalBlue
                    [void]$S.Marked.Add($p)
                }
                $p = $p.Parent
            }
        }
        $ns = $S.SelNodes.Count - $nd
        if ($S.SelNodes.Count -eq 0) { $lbScope.Text = '  검색 범위' }
        elseif ($nd -eq 0) { $lbScope.Text = ('  검색 범위  ·  범위 {0}' -f $ns) }
        else { $lbScope.Text = ('  검색 범위  ·  범위 {0} + 폴더 {1}' -f $ns, $nd) }
        if ($S.SelNodes.Count -gt $lines.Count) { $lines += ('… 외 {0}곳' -f ($S.SelNodes.Count - $lines.Count)) }
        $tip.SetToolTip($lbScope, ($lines -join "`n"))
    }

    $refreshNodes = {
        foreach ($g in $tree.Nodes) {
            foreach ($n in $g.Nodes) {
                $sc = Get-FFScope ([string]$n.Tag)
                if (-not $sc) { continue }
                $t = [string]$sc.Name + (Get-FFNodeSuffix $sc)
                if ($n.Text -ne $t) { $n.Text = $t }
                $tp = [string]$sc.Path + "`n" + (Get-FFStatusText $sc)
                if ($n.ToolTipText -ne $tp) { $n.ToolTipText = $tp }
            }
        }
    }

    $buildTree = {
        $tree.BeginUpdate()
        $tree.Nodes.Clear()
        $S.DirLoads.Clear()
        $S.Partial.Clear()
        $S.Marked.Clear()
        $groups = @{}
        foreach ($sc in $global:FFScopes) {
            if (-not $sc.Show -or -not $sc.Path) { continue }
            $g = [string]$sc.Group
            if (-not $g) { $g = '기타' }
            if (-not $groups.ContainsKey($g)) {
                $gn = $tree.Nodes.Add([string]$g)
                $gn.Name = 'G'
                $gn.Tag = $null
                $groups[$g] = $gn
            }
            $n = $groups[$g].Nodes.Add([string]$sc.Name)
            $n.Name = 'S'
            $n.Tag = [string]$sc.Id
            [void]$n.Nodes.Add((& $newPh))
        }
        foreach ($gn in $tree.Nodes) { $gn.Expand() }     # 그룹만 펼친다 (범위 아래는 사용자가 펼칠 때 읽음)
        $tree.EndUpdate()
        $S.Dirty = $true
        & $refreshNodes
    }

    # 범위(S) 체크를 적용한다.
    $applyKeys = {
        param($KeyList)
        $want = @{}
        foreach ($x in @($KeyList)) { if ($x) { $want[[string]$x] = $true } }
        $S.Guard = $true
        try {
            foreach ($g in $tree.Nodes) {
                $allOn = $g.Nodes.Count -gt 0
                foreach ($n in $g.Nodes) {
                    $n.Checked = $want.ContainsKey([string]$n.Tag)
                    if (-not $n.Checked) { $allOn = $false }
                }
                $g.Checked = $allOn
            }
        }
        finally { $S.Guard = $false }
        $S.Dirty = $true
    }

    # 하위 폴더(D) 체크를 적용한다. 폴더를 읽지 않고 경로만으로 노드를 만들어 체크하고, 그 경로까지만 펼쳐 보인다.
    #   항목 형식: "범위Id|범위 기준 상대경로" (바로가기 칸은 "이름.lnk" → 그 바로가기의 원래 폴더로 이어 감)
    $applyDirs = {
        param($DirList)
        $byId = @{}
        foreach ($g in $tree.Nodes) { foreach ($n in $g.Nodes) { $byId[[string]$n.Tag] = $n } }
        $S.Guard = $true
        $S.NoLoad = $true
        $tree.BeginUpdate()
        try {
            foreach ($d in @($DirList)) {
                $t = [string]$d
                $ix = $t.IndexOf('|')
                if ($ix -lt 1 -or $ix -ge ($t.Length - 1)) { continue }
                $cur = $byId[$t.Substring(0, $ix)]
                if (-not $cur -or $cur.Checked) { continue }       # 범위가 없어졌거나, 범위 전체가 이미 선택됨
                $path = & $nodePath $cur
                if (-not $path) { continue }
                $ok = $true
                foreach ($part in $t.Substring($ix + 1).Split('\')) {
                    if (-not $part) { continue }
                    $lk = $part.EndsWith('.lnk', [StringComparison]::OrdinalIgnoreCase)
                    $nm = $part
                    if ($lk) { $nm = $part.Substring(0, $part.Length - 4) }
                    $next = $null
                    foreach ($c in $cur.Nodes) {
                        if ([string]$c.Name -ne 'D' -or (& $isLink $c) -ne $lk) { continue }
                        if ((& $segName $c).Equals($nm, [StringComparison]::OrdinalIgnoreCase)) { $next = $c; break }
                    }
                    if (-not $next) {
                        if (-not (& $getPh $cur)) { $ok = $false; break }   # 이미 다 읽은 폴더에 없으면 사라진 폴더
                        if ($lk) {
                            # 바로가기: .lnk 하나만 읽어 원래 폴더를 찾는다 (폴더 전체는 읽지 않음)
                            $li = $null
                            if ($S.Helper) { try { $li = [FindAll9.DirList]::Resolve([FindAll7.Util]::Join($path, $part), $false) } catch { } }
                            if (-not $li -or [int]$li.Kind -ne 1) { $ok = $false; break }
                            $next = & $newLink $li
                        }
                        else { $next = & $newDir $nm ([FindAll7.Util]::Join($path, $nm)) }
                        & $insertDir $cur $next
                    }
                    if ($next.Checked) { $ok = $false; break }              # 상위 폴더가 이미 선택됨
                    if (-not $next.Tag) { $ok = $false; break }             # 연결 안 된 바로가기
                    $path = [string]$next.Tag
                    $cur = $next
                }
                if (-not $ok -or [string]$cur.Name -ne 'D') { continue }
                $cur.Checked = $true
                & $uncheckBelow $cur
                $p = $cur.Parent
                while ($p -and [string]$p.Name -ne 'G') {
                    if (-not $S.Partial.Contains($p) -and (& $getPh $p)) { [void]$S.Partial.Add($p) }
                    $p.Expand()
                    $p = $p.Parent
                }
            }
        }
        finally {
            $tree.EndUpdate()
            $S.NoLoad = $false
            $S.Guard = $false
        }
        $S.Dirty = $true
    }

    # 트리를 다시 그리면서 체크 상태를 유지한다. $NewKey 를 주면 그 범위도 체크한다.
    $rebuildTree = {
        param($NewKey)
        $stt = & $getState
        $ids = @($stt.Ids)
        if ($NewKey) { $ids += [string]$NewKey }
        $dirs = @($stt.Dirs)
        & $buildTree
        & $applyKeys $ids
        & $applyDirs $dirs
        & $markSel
    }

    # 읽어 온 하위 폴더 목록을 노드에 반영한다. (이미 있는 노드는 그대로 두고, 새 폴더는 끼워 넣고, 없어진 폴더는 뺀다)
    $finishLoad = {
        param($n, $job)
        $ph = & $getPh $n
        if ($job.Error) {
            if ($ph) { $ph.Text = '(읽지 못함 · 누르면 다시 시도)' }
            $st1.Text = ('폴더 목록을 읽지 못했습니다: {0}   ({1})' -f (& $nodePath $n), [string]$job.Error)
            return
        }
        $base = & $nodePath $n
        if (-not $base) { return }
        $names = @($job.Dirs)
        $links = @($job.LinkList)
        # 이미 있는 노드 (체크 상태를 되살리며 경로만으로 만들어 둔 것 등). 폴더는 "d:이름", 바로가기는 "l:이름" 으로 찾는다.
        $old = New-Object System.Collections.ArrayList
        $have = @{}
        foreach ($c in $n.Nodes) {
            if ([string]$c.Name -ne 'D') { continue }
            [void]$old.Add($c)
            if (& $isLink $c) { $have['l:' + (& $segName $c)] = $c } else { $have['d:' + [string]$c.Text] = $c }
        }
        $before = @(& $getKeys).Count
        $wasOpen = [bool]$n.IsExpanded
        $S.Guard = $true
        $S.NoLoad = $true
        $tree.BeginUpdate()
        try {
            # 자리표시는 맨 끝에 있다. 새 노드를 먼저 넣고 자리표시를 나중에 뺀다 (자식이 0개가 되는 순간이 없게)
            if ($old.Count -eq 0) {
                $arr = New-Object System.Collections.ArrayList
                foreach ($nm in $names) { [void]$arr.Add((& $newDir $nm ([FindAll7.Util]::Join($base, $nm)))) }
                foreach ($li in $links) { [void]$arr.Add((& $newLink $li)) }
                if ($arr.Count -gt 0) { $n.Nodes.AddRange([Windows.Forms.TreeNode[]]$arr.ToArray()) }
            }
            else {
                $seen = @{}
                $at = 0
                foreach ($nm in $names) {
                    $key = 'd:' + $nm
                    $seen[$key] = $true
                    $c = $have[$key]
                    if ($c) {
                        $ix = $n.Nodes.IndexOf($c)
                        if ($ix -ge $at) { $at = $ix + 1 }
                    }
                    else {
                        $n.Nodes.Insert($at, (& $newDir $nm ([FindAll7.Util]::Join($base, $nm))))
                        $at++
                    }
                }
                foreach ($li in $links) {
                    $key = 'l:' + [string]$li.Name
                    $seen[$key] = $true
                    $c = $have[$key]
                    $tg = ''
                    if ([int]$li.Kind -eq 1) { $tg = [string]$li.Target }
                    if ($c -and [string]$c.Tag -ne $tg) { $n.Nodes.Remove($c); $c = $null }   # 대상이 바뀌었거나 연결 상태가 바뀜
                    if ($c) {
                        $ix = $n.Nodes.IndexOf($c)
                        if ($ix -ge $at) { $at = $ix + 1 }
                    }
                    else {
                        $n.Nodes.Insert($at, (& $newLink $li))
                        $at++
                    }
                }
                foreach ($c in $old) {
                    $key = 'd:' + [string]$c.Text
                    if (& $isLink $c) { $key = 'l:' + (& $segName $c) }
                    if (-not $seen.ContainsKey($key) -and $c.Parent) { $n.Nodes.Remove($c) }
                }
            }
            if ($ph) { $n.Nodes.Remove($ph) }
            if ($wasOpen -and -not $n.IsExpanded -and $n.Nodes.Count -gt 0) { $n.Expand() }
        }
        finally {
            $tree.EndUpdate()
            $S.NoLoad = $false
            $S.Guard = $false
        }
        if ($S.Partial.Contains($n)) { $S.Partial.Remove($n) }
        $S.Dirty = $true
        $after = @(& $getKeys).Count
        & $markSel
        if ($after -lt $before) {
            $st1.Text = ('없어진 폴더의 선택을 풀었습니다 ({0}곳): {1}' -f ($before - $after), $base)
            & $ensureIdx
        }
        elseif ($names.Count -eq 0 -and $links.Count -eq 0) { $st1.Text = ('하위 폴더가 없습니다: ' + $base) }
    }

    # 노드의 하위 폴더(한 단계)를 읽기 시작한다. 150ms 안에 끝나면 그 자리에서 반영하고, 아니면 배경에서 이어 읽는다.
    #   $Force: 이미 읽은 노드도 다시 읽는다 (새로 고침)
    $startLoad = {
        param($n, [bool]$Force)
        if (-not $n) { return }
        $k = [string]$n.Name
        if ($k -ne 'S' -and $k -ne 'D') { return }
        $ph = & $getPh $n
        if (-not $ph -and -not $Force) { return }
        foreach ($l in $S.DirLoads) { if ([object]::ReferenceEquals($l.Node, $n)) { return } }
        $p = & $nodePath $n
        if (-not $p) { return }
        if ($ph) { $ph.Text = '불러오는 중…' }
        # 검색에서 건너뛰는 폴더는 트리에도 보이지 않게 한다
        $skip = New-Object System.Collections.ArrayList
        foreach ($x in $global:FFCfg.Exclude) { if ($x) { [void]$skip.Add([string]$x) } }
        if (Test-FFLocal $p) {
            foreach ($x in $global:FFLocalSkipNames) { [void]$skip.Add([string]$x) }
            if ($p -match '^[A-Za-z]:\\?$') { foreach ($x in $global:FFLocalSkip) { [void]$skip.Add([string]$x) } }
        }
        if ($S.Helper) {
            $job = [FindAll9.DirList]::Begin($p, [string[]]$skip.ToArray(), $Force)
            if ($job.Wait(150)) { & $finishLoad $n $job; return }
            [void]$S.DirLoads.Add(@{ Node = $n; Job = $job })
            $dirTimer.Start()
            return
        }
        # 트리 도우미(C#)를 쓸 수 없을 때: 그 자리에서 바로 읽는다
        $job = @{ Error = $null; Dirs = @(); LinkList = @() }
        try {
            $list = @()
            foreach ($d in [System.IO.Directory]::GetDirectories($p)) {
                $nm = [System.IO.Path]::GetFileName($d)
                if ($nm -and -not ($skip -contains $nm)) { $list += $nm }
            }
            $job.Dirs = @($list | Sort-Object)
        }
        catch { $job.Error = $_.Exception.Message }
        & $finishLoad $n $job
    }

    # "… 나머지 폴더 보기" 를 눌렀을 때: 그 폴더 전체를 읽어 보여 준다.
    $loadRest = {
        param($n)
        if (-not $n) { return }
        if ($S.Partial.Contains($n)) { $S.Partial.Remove($n) }
        & $startLoad $n $false
    }

    # 체크가 바뀐 뒤: 표시를 고치고, 선택된 곳의 색인을 준비한다.
    $afterSel = {
        & $markSel
        & $ensureIdx
    }

    $idxStatus = {
        $parts = @()
        foreach ($j in @($global:FFRt.Jobs)) { $parts += (Get-FFJobInfo $j).Text }
        if ($global:FFRt.Pend.Count -gt 0) { $parts += ('대기 ' + $global:FFRt.Pend.Count + '건') }
        if ($global:FFRt.Loads.Count -gt 0) { $parts += '색인 불러오는 중' }
        if ($parts.Count -gt 0) { $st2.Text = ('색인: ' + ($parts -join ' · ')) } else { $st2.Text = '색인 작업 없음' }
        $pend = @($global:FFRt.Pend | ForEach-Object { Get-FFName $_ })
        $st2.ToolTipText = ''
        if ($pend.Count -gt 0) { $st2.ToolTipText = ('대기 순서: ' + ($pend -join ' → ')) }
        $sel = @(& $getKeys)
        if ($sel.Count -eq 0) { $st3.Text = '검색 수준 -'; $st3.ToolTipText = '범위를 선택하십시오.'; return }
        $cov = Get-FFCoverage $sel
        if (-not $cov) { $st3.Text = '검색 수준 -'; $st3.ToolTipText = ''; return }
        $st3.Text = ('검색 수준 {0}%' -f $cov.Pct)
        $st3.ToolTipText = ('선택한 범위 중 색인으로 즉시 찾는 비율 (클릭하면 자세히)' + "`n" + ($cov.Lines -join "`n"))
    }

    # 선택된 범위의 색인을 준비한다: 있으면 메모리에 미리 올리고, 없거나 오래됐으면 대기열에 넣는다.
    $ensureIdx = {
        if ($S.Guard) { return }
        $req = @()
        foreach ($id in @(Expand-FFLinkTargets @(& $getKeys))) {
            $sc = Get-FFScope $id
            $path = [string]$id                 # 범위 Id 가 아니면 하위 폴더의 경로다
            if ($sc) { $path = [string]$sc.Path }
            if (-not $path) { continue }
            $o = Get-FFOwner $path
            if (-not $o) { continue }
            $global:FFRt.Want[[string]$o.Id] = $true
            $m = Get-FFMeta $o.Id
            if ($m) { Start-FFLoad $o.Id }
            if ((Get-FFRunning $o.Id) -or $global:FFRt.Pend.Contains([string]$o.Id)) { continue }
            $stale = (-not $m) -or ($global:FFCfg.RefreshHours -gt 0 -and $m.AgeHours -gt $global:FFCfg.RefreshHours) -or ($m -and $m.Format -lt 7)
            if ($stale -and -not $S.Asked.ContainsKey([string]$o.Id)) { $req += [string]$o.Id; $S.Asked[[string]$o.Id] = $true }
        }
        if ($req.Count -gt 0) { Request-FFIndex $req }
        & $idxStatus
    }

    # ---- UI 설정 저장/복원 ----
    $setFile = $null
    $dd = Get-FFDataDir
    if ($dd) { $setFile = Join-Path $dd 'ui6.json' }

    $saveUi = {
        if (-not $setFile) { return }
        try {
            $stt = & $getState
            $o = [pscustomobject]@{
                Keys  = @($stt.Ids); Dirs = @($stt.Dirs); LW = $left.Width
                Ext   = $cmbE.SelectedIndex; Max = $cmbM.SelectedIndex
                Days  = $cmbD.SelectedIndex; File = $chkF.Checked; Dir = $chkD.Checked
                Mode  = $(if ($rbIdx.Checked) { 'idx' } elseif ($rbLive.Checked) { 'live' } else { 'auto' })
                W     = $F.Width; H = $F.Height
                Paths = @($cmbP.Items | ForEach-Object { [string]$_ })
            }
            $o | ConvertTo-Json -Depth 3 | Set-Content -LiteralPath $setFile -Encoding UTF8
        }
        catch { }
    }

    $loadUi = {
        $first = $true
        if ($setFile -and (Test-Path -LiteralPath $setFile)) {
            try {
                $o = ConvertFrom-Json -InputObject (Get-Content -LiteralPath $setFile -Raw -Encoding UTF8)
                $keys = @($o.Keys | ForEach-Object { [string]$_ })
                & $applyKeys $keys
                $dirs = @($o.Dirs | ForEach-Object { [string]$_ })
                & $applyDirs $dirs
                if ($o.LW -ge 180 -and $o.LW -le 900) { $left.Width = [int]$o.LW }
                if ($null -ne $o.Ext -and $o.Ext -ge 0) { $cmbE.SelectedIndex = [int]$o.Ext }
                if ($null -ne $o.Max -and $o.Max -ge 0) { $cmbM.SelectedIndex = [int]$o.Max }
                if ($null -ne $o.Days -and $o.Days -ge 0) { $cmbD.SelectedIndex = [int]$o.Days }
                if ($null -ne $o.File) { $chkF.Checked = [bool]$o.File }
                if ($null -ne $o.Dir) { $chkD.Checked = [bool]$o.Dir }
                if ($o.Mode -eq 'idx') { $rbIdx.Checked = $true }
                elseif ($o.Mode -eq 'live') { $rbLive.Checked = $true }
                else { $rbAuto.Checked = $true }
                if ($o.W -gt 700 -and $o.H -gt 400) { $F.Size = New-Object Drawing.Size([int]$o.W, [int]$o.H) }
                if ($o.Paths) { foreach ($pp in @($o.Paths)) { if ($pp) { [void]$cmbP.Items.Add([string]$pp) } } }
                $first = $false
            }
            catch { $S.Guard = $false }
        }
        if ($first) {
            # 처음에는 드라이브 그룹 전체를 선택해 둔다
            $S.Guard = $true
            foreach ($g in $tree.Nodes) {
                if ([string]$g.Text -eq '드라이브') { $g.Checked = $true; foreach ($n in $g.Nodes) { $n.Checked = $true } }
            }
            $S.Guard = $false
        }
    }

    # ---- 결과 표시 ----
    $addRow = {
        param($r)
        $it = New-Object Windows.Forms.ListViewItem ([string]$r.Name)
        [void]$it.SubItems.Add($(if ($r.Modified) { '{0:yy-MM-dd HH:mm}' -f $r.Modified } else { '' }))
        [void]$it.SubItems.Add($(if ($r.Created) { '{0:yy-MM-dd HH:mm}' -f $r.Created } else { '' }))
        [void]$it.SubItems.Add($(if ($null -ne $r.SizeKB) { '{0:N0}' -f $r.SizeKB } else { '' }))
        [void]$it.SubItems.Add([string]$r.Path)
        $it.Tag = [string]$r.Path
        if ($r.Type -eq 'DIR') { $it.ForeColor = [Drawing.Color]::DarkGoldenrod }
        [void]$lv.Items.Add($it)
    }

    $redraw = {
        $v = $S.Rows.ToArray()
        $filt = $txtFil.Text
        if ($filt) {
            $pat = '*' + [System.Management.Automation.WildcardPattern]::Escape($filt) + '*'
            $v = @($v | Where-Object { $_.Name -like $pat -or $_.Path -like $pat })
        }
        if ($S.SortCol -ge 0) {
            $prop = @('Name', 'Modified', 'Created', 'SizeKB', 'Path')[$S.SortCol]
            $v = @($v | Sort-Object $prop -Descending:$S.SortDesc)
        }
        $lv.BeginUpdate(); $lv.Items.Clear()
        foreach ($r in $v) { & $addRow $r }
        $lv.EndUpdate()
    }

    # ---- 검색 ----
    $getOpts = {
        $exts = switch ($cmbE.SelectedItem) {
            '엑셀' { @('.xlsx', '.xls', '.xlsm') }
            'PDF' { @('.pdf') }
            '한글' { @('.hwp', '.hwpx') }
            '워드' { @('.docx', '.doc') }
            'PPT' { @('.pptx', '.ppt') }
            default { @() }
        }
        $max = switch ($cmbM.SelectedItem) {
            '100' { 100 } '300' { 300 } '1000' { 1000 } '5000' { 5000 } default { 0 }
        }
        $days = switch ($cmbD.SelectedItem) {
            '1주' { 7 } '1개월' { 30 } '6개월' { 180 } '1년' { 365 } default { 0 }
        }
        return @{ Exts = @($exts); Max = $max; Days = $days; WantFile = $chkF.Checked; WantDir = $chkD.Checked }
    }

    $doSearch = {
        if ($S.Busy) { return }
        $qs = $txtQ.Text.Trim()
        if (-not $qs) { $st1.Text = '검색어를 입력하십시오.'; return }
        $sel = @(& $getKeys)
        $ps = $cmbP.Text.Trim()

        # 경로 칸에 실제 존재하는 절대경로를 넣었다면 그 폴더를 범위로 삼는다.
        $rootOverride = $null
        $pq = $null
        if ($ps) {
            $cand = Get-FFRootForm $ps
            if (($cand -match '^[A-Za-z]:' -or $cand.StartsWith('\\')) -and [System.IO.Directory]::Exists($cand)) { $rootOverride = $cand }
            else { $pq = [FindAll7.Query]::Parse($ps) }
        }
        $targets = @()
        if ($rootOverride) { $targets = @($rootOverride) } else { $targets = $sel }
        if ($targets.Count -eq 0) { $st1.Text = '왼쪽에서 검색 범위를 선택하거나 경로를 입력하십시오.'; return }

        $o = & $getOpts
        if (-not $o.WantFile -and -not $o.WantDir) { $st1.Text = '파일 또는 폴더 중 하나는 선택해야 합니다.'; return }
        $q = [FindAll7.Query]::Parse($qs)
        $mode = 'auto'
        if ($rbIdx.Checked) { $mode = 'idx' } elseif ($rbLive.Checked) { $mode = 'live' }
        $plan = Get-FFPlan -Targets $targets -Mode $mode
        $cut = [long]0
        if ($o.Days -gt 0) { $cut = (Get-Date).AddDays(-$o.Days).Ticks }

        $note = ''
        if ($rootOverride) { $note = "  [경로: $rootOverride]" }
        elseif ($pq) { $note = "  [경로 포함: $ps]" }
        $nLink = @(Expand-FFLinkTargets $targets).Count - @($targets).Count
        if ($nLink -gt 0) { $note += ('  [바로가기 대상 {0}곳 포함]' -f $nLink) }
        $S.Note = $note
        $S.CovText = ''
        $cov = Get-FFCoverage $targets
        if ($cov -and $mode -ne 'live') { $S.CovText = ('  ·  검색 수준 {0}%' -f $cov.Pct) }

        $S.Rows.Clear(); $lv.Items.Clear()
        $S.Busy = $true
        $S.Live = $false
        $S.IdxCount = 0
        $btnGo.Enabled = $false
        try {
            $msg = ''
            if ($plan.Idx.Count -gt 0) {
                $st1.Text = '색인 검색 중... (처음 한 번은 색인을 메모리에 올리느라 몇 초 걸릴 수 있습니다)'
                $st1.GetCurrentParent().Refresh()
                $sw = [System.Diagnostics.Stopwatch]::StartNew()
                $rows = Invoke-FFIndexSearch -Plan $plan -Q $q -PQ $pq -Exts $o.Exts -WantFile $o.WantFile -WantDir $o.WantDir -Max $o.Max -Cut $cut -Pump $S.Pump
                foreach ($r in $rows) { [void]$S.Rows.Add($r) }
                $sw.Stop()
                $S.IdxCount = $S.Rows.Count
                & $redraw
                $msg = ('색인 {0}건 / {1:N0}ms' -f $S.IdxCount, $sw.Elapsed.TotalMilliseconds)
            }
            if ($plan.Missing.Count -gt 0) { $msg += ('   색인 없는 범위 제외: ' + ($plan.Missing -join ', ')) }
            $remain = 0
            if ($o.Max -gt 0) { $remain = $o.Max - $S.Rows.Count }
            if ($plan.Live.Count -gt 0) {
                if ($o.Max -gt 0 -and $remain -le 0) { $msg += '   (최대 건수에 도달해 실시간 보충 생략)' }
                else {
                    $S.Scan = Start-FFLive -Roots $plan.Live -Q $q -PQ $pq -Exts $o.Exts -WantFile $o.WantFile -WantDir $o.WantDir -Max $remain -Cut $cut
                    $S.Live = $true
                    $S.LiveMsg = $msg
                    $btnStop.Enabled = $true
                    $st1.Text = ('실시간 검색 중... (색인 없는 범위: ' + ($plan.Live -join ', ') + ')  [중지] 가능' + $note)
                    return   # 나머지는 타이머가 수집
                }
            }
            if (-not $msg) { $msg = '검색할 대상이 없습니다.' }
            $st1.Text = $msg + $S.CovText + $note
            if ($S.Rows.Count -eq 0) { $st1.Text += '   조건을 넓혀 보십시오.' }
        }
        catch {
            $st1.Text = '검색 오류: ' + $_.Exception.Message
        }
        finally {
            if (-not $S.Live) { $S.Busy = $false; $btnGo.Enabled = $true }
        }
    }

    $pushPathHistory = {
        param($p)
        if (-not $p) { return }
        $i = $cmbP.Items.IndexOf($p)
        if ($i -ge 0) { $cmbP.Items.RemoveAt($i) }
        $cmbP.Items.Insert(0, $p)
        while ($cmbP.Items.Count -gt 12) { $cmbP.Items.RemoveAt($cmbP.Items.Count - 1) }
    }

    # 범위 추가 (경로 대화상자) → 저장 → 트리에 체크된 채로 표시
    $addScopeUi = {
        param([string]$Path)
        $r = Show-FFPathDialog -Title '검색 범위 추가' -Path $Path -Groups (Get-FFGroupNames)
        if (-not $r) { return }
        $sc = Add-FFScope -Path $r.Path -Name $r.Name -Group $r.Group -Index ([bool]$r.Index)
        if (-not $sc) { $st1.Text = '유효한 폴더 경로가 아닙니다.'; return }
        if ([bool]$r.Index -and -not $sc.Index) { $sc.Index = $true; Save-FFConfig }
        Reset-FFAfterEdit
        & $rebuildTree $sc.Id
        & $ensureIdx
        $st1.Text = ('범위 추가: [{0}] {1}  ({2})' -f $sc.Group, $sc.Name, (Get-FFStatusText $sc))
    }

    $editScopeUi = {
        param([string]$Id)
        $sc = Get-FFScope $Id
        if (-not $sc) { return }
        $r = Show-FFPathDialog -Title '검색 범위 편집' -Path $sc.Path -Name $sc.Name -Group $sc.Group -Index ([bool]$sc.Index) -Groups (Get-FFGroupNames) -AllowDelete
        if (-not $r) { return }
        if ($r.Delete) {
            Remove-FFScope $Id
            & $rebuildTree
            $st1.Text = '범위를 목록에서 뺐습니다: ' + $sc.Name
            return
        }
        $sc.Path = $r.Path; $sc.Name = $r.Name; $sc.Group = $r.Group; $sc.Index = [bool]$r.Index; $sc.Show = $true
        Save-FFConfig
        Reset-FFAfterEdit
        & $rebuildTree
        & $ensureIdx
        $st1.Text = '범위를 고쳤습니다: ' + $sc.Name
    }

    # ---- 이벤트 ----
    $btnPick.Add_Click({
            $fb = New-Object Windows.Forms.FolderBrowserDialog
            $fb.Description = '이 폴더 안에서만 찾습니다.'
            if ($fb.ShowDialog() -eq 'OK') { $cmbP.Text = Get-FFRootForm $fb.SelectedPath; & $pushPathHistory $cmbP.Text }
        })
    $btnClr.Add_Click({ $cmbP.Text = ''; $st1.Text = '경로 조건을 해제했습니다.' })
    $btnFav.Add_Click({
            $p = Get-FFRootForm $cmbP.Text
            if (-not $p -or -not [System.IO.Directory]::Exists($p)) { $p = '' }
            & $addScopeUi $p
        })
    $btnFavAdd.Add_Click({ & $addScopeUi '' })
    $btnFavDel.Add_Click({
            $n = $tree.SelectedNode
            if (-not $n -or [string]$n.Name -ne 'S') { $st1.Text = '삭제할 범위(드라이브·팀·내 경로)를 트리에서 먼저 고르십시오. 하위 폴더는 체크만 풀면 됩니다.'; return }
            $sc = Get-FFScope ([string]$n.Tag)
            if (-not $sc) { return }
            $r = [Windows.Forms.MessageBox]::Show(('[' + $sc.Name + '] 를 목록에서 뺄까요? (폴더 자체는 지워지지 않습니다)'), '경로 삭제', 'YesNo', 'Question')
            if ($r -ne 'Yes') { return }
            Remove-FFScope $sc.Id
            & $rebuildTree
            $st1.Text = '범위를 목록에서 뺐습니다: ' + $sc.Name
        })
    $btnSet.Add_Click({
            if (Show-FFScopeDialog) {
                & $rebuildTree
                & $ensureIdx
                $st1.Text = '범위 설정을 저장했습니다. 색인은 표의 순서대로 진행됩니다.'
            }
        })

    $btnGo.Add_Click($doSearch)
    $txtQ.Add_KeyDown({
            param($sender, $e)
            if ($e.KeyCode -eq 'Enter') {
                $e.SuppressKeyPress = $true
                if ($cmbP.Text.Trim()) { & $pushPathHistory $cmbP.Text.Trim() }
                & $doSearch
            }
        })
    $cmbP.Add_KeyDown({
            param($sender, $e)
            if ($e.KeyCode -eq 'Enter') { $e.SuppressKeyPress = $true; & $pushPathHistory $cmbP.Text.Trim(); & $doSearch }
        })
    $btnStop.Add_Click({ if ($S.Scan) { $S.Scan.Stop = $true } })

    # 체크 규칙: "체크한 곳만 찾는다".
    #   - 하위 폴더를 체크하면 상위(범위·폴더)의 체크를 풀고, 상위를 체크하면 그 아래의 체크를 푼다
    #   - 그룹을 체크하면 그 그룹의 범위를 모두 체크한다
    $tree.Add_AfterCheck({
            param($sender, $e)
            $S.Dirty = $true
            if ($S.Guard) { return }
            try {
                $n = $e.Node
                $k = [string]$n.Name
                $note = ''
                $S.Guard = $true
                try {
                    if ($k -eq 'P') { $n.Checked = $false }
                    elseif ($k -eq 'D' -and -not $n.Tag) { $n.Checked = $false; $note = '#broken' }
                    elseif ($k -eq 'G') {
                        foreach ($c in $n.Nodes) {
                            $c.Checked = $n.Checked
                            if ($n.Checked) { & $uncheckBelow $c }
                        }
                    }
                    else {
                        if ($n.Checked) {
                            & $uncheckBelow $n
                            $p = $n.Parent
                            while ($p) {
                                if ($p.Checked) {
                                    if ([string]$p.Name -ne 'G') { $note = & $nodeLabel $p }
                                    $p.Checked = $false
                                }
                                $p = $p.Parent
                            }
                        }
                        & $syncGroups
                    }
                }
                finally { $S.Guard = $false }
                if ($k -eq 'P') { & $loadRest $n.Parent; return }
                if ($note -eq '#broken') { $st1.Text = '이 바로가기는 대상 폴더에 접근할 수 없어 고를 수 없습니다. (우클릭 → 하위 폴더 새로 고침으로 다시 확인)'; return }
                & $afterSel
                if ($note) { $st1.Text = ('상위 [{0}] 의 전체 선택을 풀고 체크한 폴더만 남겼습니다.   (이 폴더 하나만 찾으려면: 우클릭 → 이 범위만 선택)' -f $note) }
            }
            catch { $st1.Text = "오류: $($_.Exception.Message)" }
        })
    # (+) 를 눌러 펼칠 때 그 폴더의 하위 폴더를 읽는다.
    $tree.Add_BeforeExpand({
            param($sender, $e)
            if ($S.NoLoad) { return }
            try {
                $k = [string]$e.Node.Name
                if ($k -ne 'S' -and $k -ne 'D') { return }
                if ($S.Partial.Contains($e.Node)) { return }     # 체크한 경로만 보여 주는 중 → "… 나머지 폴더 보기" 로 읽는다
                & $startLoad $e.Node $false
            }
            catch { $st1.Text = "오류: $($_.Exception.Message)" }
        })
    $tree.Add_AfterCollapse({
            param($sender, $e)
            if ($S.Partial.Contains($e.Node)) { $S.Partial.Remove($e.Node) }   # 접었다가 다시 펼치면 전체를 읽는다
        })
    $tree.Add_NodeMouseClick({
            param($sender, $e)
            if ($e.Button -eq [Windows.Forms.MouseButtons]::Right) { $tree.SelectedNode = $e.Node; return }
            try { if ([string]$e.Node.Name -eq 'P') { & $loadRest $e.Node.Parent } }
            catch { $st1.Text = "오류: $($_.Exception.Message)" }
        })

    $tcm = New-Object Windows.Forms.ContextMenuStrip
    [void]$tcm.Items.Add('이 범위만 선택', $null, {
            $n = $tree.SelectedNode
            if (-not $n -or [string]$n.Name -eq 'P') { return }
            $S.Guard = $true
            try {
                & $uncheckAll
                $n.Checked = $true
                if ([string]$n.Name -eq 'G') { foreach ($c in $n.Nodes) { $c.Checked = $true } }
                & $syncGroups
            }
            finally { $S.Guard = $false }
            $S.Dirty = $true
            & $afterSel
        })
    [void]$tcm.Items.Add('지금 색인 (우선)', $null, {
            $n = $tree.SelectedNode
            if (-not $n) { return }
            $paths = @()
            if ([string]$n.Name -eq 'G') { foreach ($c in $n.Nodes) { $paths += (& $nodePath $c) } }
            else { $paths += (& $nodePath $n) }
            $first = @()
            foreach ($p in $paths) {
                if (-not $p) { continue }
                $o = Get-FFOwner $p
                if ($o -and -not (Get-FFRunning $o.Id) -and -not ($first -contains [string]$o.Id)) { $first += [string]$o.Id }
            }
            if ($first.Count -eq 0) { $st1.Text = '색인 대상이 아니거나 이미 색인 중입니다. (범위 설정에서 "색인" 을 켜십시오)'; return }
            foreach ($id in $first) { $global:FFRt.Pend.Remove($id) }
            for ($i = $first.Count - 1; $i -ge 0; $i--) { $global:FFRt.Pend.Insert(0, $first[$i]) }
            Start-FFNextJobs
            & $idxStatus
            $st1.Text = '대기열 맨 앞에 넣었습니다: ' + (($first | ForEach-Object { Get-FFName $_ }) -join ', ')
        })
    [void]$tcm.Items.Add('하위 폴더 새로 고침', $null, {
            $n = $tree.SelectedNode
            if ($n -and [string]$n.Name -eq 'P') { $n = $n.Parent }
            if ($n -and [string]$n.Name -eq 'D' -and -not $n.Tag) { $n = $n.Parent }   # 연결 안 된 바로가기 → 그 바로가기가 있는 폴더를 다시 읽는다
            if (-not $n -or ([string]$n.Name -ne 'S' -and [string]$n.Name -ne 'D')) { $st1.Text = '범위나 폴더를 먼저 고르십시오.'; return }
            if ($S.Partial.Contains($n)) { $S.Partial.Remove($n) }
            & $startLoad $n $true
            $n.Expand()
        })
    [void]$tcm.Items.Add('탐색기에서 열기', $null, {
            $p = & $nodePath $tree.SelectedNode
            if (-not $p) { return }
            if (-not (Show-FFInExplorer $p)) { $st1.Text = '열 수 없습니다: ' + $p }
        })
    [void]$tcm.Items.Add('경로 복사', $null, {
            $p = & $nodePath $tree.SelectedNode
            if ($p) { [Windows.Forms.Clipboard]::SetText($p) }
        })
    [void]$tcm.Items.Add('이 폴더를 검색 범위로 저장…', $null, {
            $n = $tree.SelectedNode
            if ($n -and [string]$n.Name -eq 'D' -and $n.Tag) { & $addScopeUi ([string]$n.Tag) }
            else { $st1.Text = '하위 폴더를 고른 뒤 사용하십시오. (범위 자체는 [편집] 으로 고칩니다)' }
        })
    [void]$tcm.Items.Add('편집 (이름·그룹·경로·색인)…', $null, {
            $n = $tree.SelectedNode
            if ($n -and [string]$n.Name -eq 'S') { & $editScopeUi ([string]$n.Tag) }
            else { $st1.Text = '편집은 검색 범위(드라이브·팀·내 경로)에서만 됩니다.' }
        })
    [void]$tcm.Items.Add('범위 설정 열기…', $null, { $btnSet.PerformClick() })
    $tree.ContextMenuStrip = $tcm

    $btnAll.Add_Click({
            $S.Guard = $true
            try {
                & $uncheckAll
                foreach ($g in $tree.Nodes) { $g.Checked = $true; foreach ($n in $g.Nodes) { $n.Checked = $true } }
            }
            finally { $S.Guard = $false }
            $S.Dirty = $true
            & $afterSel
        })
    $btnNone.Add_Click({
            $S.Guard = $true
            try { & $uncheckAll }
            finally { $S.Guard = $false }
            $S.Dirty = $true
            & $markSel
            & $idxStatus
        })

    $btnIdx.Add_Click({
            $keys = @(Expand-FFLinkTargets @(& $getKeys))
            if ($keys.Count -eq 0) { $st1.Text = '범위를 먼저 선택하십시오.'; return }
            # 하위 폴더는 그 폴더를 담당하는 색인(상위 드라이브)을 갱신한다
            $ids = @()
            foreach ($k in $keys) {
                $sc = Get-FFScope $k
                if ($sc) { if (-not ($ids -contains [string]$sc.Id)) { $ids += [string]$sc.Id }; continue }
                $o = Get-FFOwner $k
                if ($o -and -not ($ids -contains [string]$o.Id)) { $ids += [string]$o.Id }
            }
            if ($ids.Count -eq 0) { $st1.Text = '선택한 폴더는 색인 대상이 아닙니다. (실시간으로 찾습니다)'; return }
            Request-FFIndex $ids
            & $idxStatus
            $st1.Text = '색인 갱신을 대기열에 넣었습니다 (우선순위 순). 검색은 계속 사용할 수 있습니다.'
        })

    $st3.Add_Click({
            $sel = @(& $getKeys)
            if ($sel.Count -eq 0) { return }
            $cov = Get-FFCoverage $sel
            if (-not $cov) { return }
            $txt = ('검색 수준 {0}%' -f $cov.Pct) + "`n`n" + '선택한 범위 중 "지금 색인으로 즉시 찾을 수 있는" 비율입니다.' + "`n" +
            '직전 색인 건수를 가중치로 씁니다. 색인이 없는 부분은 [자동] 모드에서 실시간으로 이어서 찾습니다.' + "`n`n" + ($cov.Lines -join "`n")
            [void][Windows.Forms.MessageBox]::Show($txt, '검색 수준')
        })

    $btnCsv.Add_Click({
            if ($S.Rows.Count -eq 0) { $st1.Text = '내보낼 결과가 없습니다.'; return }
            $dlg = New-Object Windows.Forms.SaveFileDialog
            $dlg.Filter = 'CSV 파일|*.csv'
            $dlg.FileName = ('findall_{0:yyyyMMdd_HHmm}.csv' -f (Get-Date))
            if ($dlg.ShowDialog() -eq 'OK') {
                try {
                    $S.Rows.ToArray() | Select-Object Type, Name, SizeKB, Modified, Created, Path |
                        Export-Csv -LiteralPath $dlg.FileName -Encoding UTF8 -NoTypeInformation
                    $st1.Text = "저장 완료: $($dlg.FileName)"
                }
                catch { $st1.Text = "저장 실패: $($_.Exception.Message)" }
            }
        })

    $txtFil.Add_TextChanged($redraw)

    $lv.Add_ColumnClick({
            param($sender, $e)
            if ($S.SortCol -eq $e.Column) { $S.SortDesc = -not $S.SortDesc } else { $S.SortCol = $e.Column; $S.SortDesc = $true }
            & $redraw
        })

    $openSel = {
        if ($lv.SelectedItems.Count) {
            try { Invoke-Item -LiteralPath $lv.SelectedItems[0].Tag }
            catch { $st1.Text = "열 수 없습니다: $($_.Exception.Message)" }
        }
    }
    $openDir = {
        if (-not $lv.SelectedItems.Count) { return }
        $p = [string]$lv.SelectedItems[0].Tag
        if (-not (Show-FFInExplorer $p)) { $st1.Text = "위치를 열 수 없습니다. 경로가 바뀌었을 수 있습니다: $p" }
    }
    $copyPath = { if ($lv.SelectedItems.Count) { [Windows.Forms.Clipboard]::SetText([string]$lv.SelectedItems[0].Tag) } }
    $drillIn = {
        if (-not $lv.SelectedItems.Count) { return }
        $p = [string]$lv.SelectedItems[0].Tag
        if (-not (Test-Path -LiteralPath $p -PathType Container)) { $p = Split-Path $p -Parent }
        $cmbP.Text = $p
        & $pushPathHistory $p
        & $doSearch
    }
    $saveAsScope = {
        if (-not $lv.SelectedItems.Count) { return }
        $p = [string]$lv.SelectedItems[0].Tag
        if (-not (Test-Path -LiteralPath $p -PathType Container)) { $p = Split-Path $p -Parent }
        & $addScopeUi $p
    }

    $openNeKan = {
        if (-not $lv.SelectedItems.Count) { return }
        $p = [string]$lv.SelectedItems[0].Tag
        $isDir = Test-Path -LiteralPath $p -PathType Container
        if (-not (Send-FFToNeKan $p $isDir)) { $st1.Text = '네칸에 위치를 보내지 못했습니다.' }
        else { $st1.Text = "네칸에서 위치를 엽니다: $p" }
    }
    $openDefault = { if ($global:NKFFLinked -and (Test-FFNeKanRunning)) { & $openNeKan } else { & $openSel } }

    $lv.Add_DoubleClick($openDefault)
    $lv.Add_KeyDown({
            param($sender, $e)
            if ($e.KeyCode -eq 'Enter') { if ($e.Control) { & $openDir } else { & $openDefault } }
            if ($e.Control -and $e.KeyCode -eq 'C') { & $copyPath }
        })

    $cm = New-Object Windows.Forms.ContextMenuStrip
    [void]$cm.Items.Add('열기', $null, $openSel)
    $miNeKan = $cm.Items.Add('네칸에서 위치 열기', $null, $openNeKan)
    [void]$cm.Items.Add('탐색기에서 위치 열기', $null, $openDir)
    [void]$cm.Items.Add('경로 복사', $null, $copyPath)
    [void]$cm.Items.Add('이 폴더에서 다시 검색', $null, $drillIn)
    [void]$cm.Items.Add('이 폴더를 검색 범위로 저장…', $null, $saveAsScope)
    $cm.Add_Opening({ $miNeKan.Enabled = (Test-FFNeKanRunning) })
    $lv.ContextMenuStrip = $cm

    # ---- 네칸에서 온 요청 적용 (to-findall.json) ----
    $applyLink = {
        $rq = Read-FFLinkFile 'to-findall.json'
        if (-not $rq) { return }
        if ($F.WindowState -eq 'Minimized') { $F.WindowState = 'Normal' }
        $F.TopMost = $true; $F.TopMost = $false
        $F.Activate()
        $fd = [string]$rq.folder
        if ($fd) { try { & $pushPathHistory $fd } catch { } }   # 경로 칸 목록에만 넣고, 경로 칸 자체는 바꾸지 않는다
        $q = [string]$rq.query
        if ($q.Trim()) { $txtQ.Text = $q.Trim(); if (-not $S.Busy) { & $doSearch } }
        $txtQ.Focus(); $txtQ.SelectAll()
    }

    # ---- 타이머 ----
    $timer = New-Object Windows.Forms.Timer
    $timer.Interval = 300
    $timer.Add_Tick({
            try {
                & $applyLink
                # 실시간 검색 수집
                if ($S.Scan) {
                    $sc = $S.Scan
                    $done = $sc.Done
                    $n = 0
                    $item = $null
                    while ($sc.Results.TryDequeue([ref]$item)) { [void]$S.Rows.Add($item); $n++ }
                    if ($n -gt 0) {
                        if ($S.SortCol -ge 0 -or $txtFil.Text) { & $redraw }
                        else {
                            $lv.BeginUpdate()
                            for ($i = $S.Rows.Count - $n; $i -lt $S.Rows.Count; $i++) { & $addRow $S.Rows[$i] }
                            $lv.EndUpdate()
                        }
                    }
                    if ($done) {
                        $S.Scan = $null; $S.Busy = $false; $S.Live = $false
                        $btnGo.Enabled = $true; $btnStop.Enabled = $false
                        $t = ('실시간 {0}건 / 폴더 {1:N0}개 / {2}' -f ($S.Rows.Count - $S.IdxCount), $sc.DirsDone, (Format-FFSec $sc.Seconds))
                        if ($S.LiveMsg) { $t = $S.LiveMsg + '   +   ' + $t }
                        if ($sc.Skipped -gt 0) { $t += (' · 접근 불가 {0:N0}' -f $sc.Skipped) }
                        if ($sc.Stop -and -not $sc.MaxReached) { $t += ' (중지됨)' }
                        if ($sc.MaxReached) { $t += ' (최대 건수 도달)' }
                        $st1.Text = $t + $S.CovText + $S.Note
                    }
                    else {
                        $st1.Text = ('실시간 검색 중... {0}건 | 폴더 {1:N0}개 | {2}' -f $S.Rows.Count, $sc.DirsDone, (Format-FFSec $sc.Seconds))
                    }
                }
                # 백그라운드 색인 · 불러오기
                foreach ($m in (Update-FFJobs)) { $S.Msg = $m }
                $S.Tick++
                if (($S.Tick % 3) -eq 0) { & $idxStatus }
                if (($S.Tick % 7) -eq 0) { & $refreshNodes }
                if (($S.Tick % 1000) -eq 0) { [void](Invoke-FFAutoIndex) }   # 약 5분마다 오래된 색인 점검
                if ($S.Msg -and -not $S.Busy) { $st1.Text = $S.Msg; $S.Msg = '' }
            }
            catch {
                $st1.Text = "오류: $($_.Exception.Message)"
            }
        })

    # vF8: 배경에서 읽은 하위 폴더 목록을 트리에 반영한다 (읽는 중인 것이 있을 때만 돈다)
    $dirTimer = New-Object Windows.Forms.Timer
    $dirTimer.Interval = 60
    $dirTimer.Add_Tick({
            try {
                foreach ($l in @($S.DirLoads)) {
                    if (-not $l.Job.Done) { continue }
                    $S.DirLoads.Remove($l)
                    & $finishLoad $l.Node $l.Job
                }
                if ($S.DirLoads.Count -eq 0) { $dirTimer.Stop() }
            }
            catch {
                $S.DirLoads.Clear()
                $dirTimer.Stop()
                $st1.Text = "오류: $($_.Exception.Message)"
            }
        })

    # ---- 초기화 ----
    & $buildTree
    & $loadUi
    $S.Dirty = $true
    & $markSel
    $F.Add_Shown({
            $txtQ.Focus()
            $timer.Start()
            $st1.Text = '검색어 입력 후 Enter.   공백=AND, "구문", OR, -제외   |   경로 칸: 폴더 이름 일부 또는 전체 경로'
            # 실행 시 1회: 없거나 오래된 색인을 우선순위대로 배경 생성 (묻지 않음)
            $queued = Invoke-FFAutoIndex
            if ($queued.Count -gt 0) {
                foreach ($qk in $queued) { $S.Asked[[string]$qk] = $true }
                $st1.Text = ('색인 자동 생성/갱신 순서: ' + (($queued | ForEach-Object { Get-FFName $_ }) -join ' → ') + '   (검색은 그대로 쓰실 수 있습니다)')
            }
            & $ensureIdx
            & $refreshNodes
            & $applyLink
            # 네칸이 최소화로 함께 띄운 경우: 최소화된 이 창이 키보드 초점을 가져가지 않도록 네칸에 돌려준다
            if ($global:NKFFStartMin -and $F.WindowState -eq 'Minimized' -and [Windows.Forms.Form]::ActiveForm -eq $F -and (Test-FFNeKanRunning)) {
                try { Add-Type -AssemblyName Microsoft.VisualBasic; [Microsoft.VisualBasic.Interaction]::AppActivate('네칸 NeKan') } catch { }
            }
            # vF7: 실행 시 드라이브를 자동 정리했다면 한 번 알린다 (바뀐 것이 없으면 아무것도 띄우지 않음)
            $dr = @($global:FFRt.DriveReport)
            if ($dr.Count -gt 0) {
                $global:FFRt.DriveReport = @()
                $msg = "드라이브 연결이 바뀐 것을 확인해 검색 범위를 자동으로 정리했습니다.`n`n" + ($dr -join "`n") +
                "`n`n(콘솔에서 ffdrives 로 다시 점검할 수 있습니다)"
                [void][Windows.Forms.MessageBox]::Show($msg, '드라이브 자동 정리', 'OK', 'Information')
            }
        })
    $F.Add_FormClosing({
            param($sender, $e)
            if ($global:FFRt.Jobs.Count -gt 0) {
                $names = (@($global:FFRt.Jobs) | ForEach-Object { (Get-FFJobInfo $_).Text }) -join "`n"
                $msg = "색인이 진행 중입니다.`n$names`n`n지금 닫으면 진행 중인 색인은 버려지고 다음 실행 때 다시 만듭니다. (기존 색인은 그대로)`n닫을까요?"
                $r = [Windows.Forms.MessageBox]::Show($msg, '닫기', 'YesNo', 'Question')
                if ($r -ne 'Yes') { $e.Cancel = $true; return }
            }
            & $saveUi
            if ($S.Scan) { $S.Scan.Stop = $true }
            Stop-FFJobs
            $timer.Stop()
            $dirTimer.Stop()
        })

    try {
        $tbDir = Get-FFDataDir
        $tbIcon = if ($tbDir) { Save-TBIconFile 'FindAll' (Join-Path $tbDir 'FindAll.ico') } else { $null }
        [void](Enable-TBTaskbar $F 'NeKan.FindAll' 'FindAll' 'FindAll' $tbIcon $(if ($global:NKFFLinked) { [Environment]::CommandLine } else { $null }))
    } catch { }
    if ($global:NKFFStartMin) { $F.WindowState = 'Minimized' }
    [void]$F.ShowDialog()
    try { $timer.Dispose(); $dirTimer.Dispose(); $F.Dispose() } catch { }
    Exit-FFSingle
}

# ---------------------------------------------------------------------
# 10. 로드
# ---------------------------------------------------------------------
if ((Get-Location).Path -notmatch '^C:\\') { Set-Location 'C:\' }

if (-not (Enter-FFSingle)) {
    Show-FFExisting      # 이미 열린 창이 있으면 드라이브 점검·정리(색인 임시 파일 삭제 포함)를 하지 않는다
}
elseif (Initialize-FFEngine) {
    [void](Initialize-FFTreeHelper)   # vF9: 바로가기 읽기에도 쓰므로 창을 열기 전에 준비
    $d = Get-FFDataDir
    if ($d) { Write-Host "데이터 폴더: $d" -ForegroundColor DarkGray }
    if (-not (Import-FFConfig)) { Initialize-FFConfig }
    Write-Host '드라이브 연결 점검 중...' -ForegroundColor DarkGray
    [void](Repair-FFDrives)      # vF7: 문자가 바뀌거나 중복 연결된 드라이브를 실제 네트워크 경로 기준으로 정리
    Sync-FFDrives
    [void](Invoke-FFDetect)
    Remove-FFOrphans

    Write-Host ''
    Write-Host '준비 완료.  ffgui = 창 / ff = 콘솔 검색 / ffscope = 범위·우선순위 / ffindex = 색인 / ffdrives = 드라이브 점검 / ffdiag = 진단' -ForegroundColor Cyan
    Write-Host '검색어 문법:  정산 최종 (모두 포함)  "정산 최종" (구문)  정산 OR 최종  정산 -백업' -ForegroundColor DarkGray
    Write-Host ''

    ffgui
} else {
    Exit-FFSingle
    if ($global:NKFFLinked) {
        Add-Type -AssemblyName System.Windows.Forms
        [void][Windows.Forms.MessageBox]::Show('FindAll 검색 엔진을 준비하지 못했습니다. (보안 정책으로 Add-Type 이 막혔을 수 있습니다)', 'FindAll')
    }
}
'@
$script:NKLinkCheckAt = [datetime]::MinValue
$script:NKFindAllWatchAt = $null
$script:NKFindAllProc = $null
$script:NKLinkDirOverride = $null
# FindAll 원본을 %LOCALAPPDATA%\NeKan\FindAll.ps1 로 꺼내 별도 PowerShell 창으로 띄우고, link 폴더의 작은 JSON 파일로 요청을 주고받는다.
function Get-NKFindAllText {
    $src = Get-Variable -Name NKFindAllSource -Scope Script -ValueOnly -ErrorAction SilentlyContinue
    if ([string]::IsNullOrEmpty($src)) { throw '이 네칸 파일에는 FindAll 원본이 들어 있지 않습니다.' }
    $lines = foreach ($line in ($src -split "\r?\n")) { if ($line.StartsWith('~')) { $line.Substring(1) } else { $line } }
    return (@($lines) -join "`r`n") + "`r`n"
}

function Get-NKLinkDir {
    if ($script:NKLinkDirOverride) { return [string]$script:NKLinkDirOverride }
    return [IO.Path]::Combine([Environment]::GetFolderPath('LocalApplicationData'),'NeKan','link')
}

function Write-NKLinkFile([string]$Name,[hashtable]$Data) {
    $dir = Get-NKLinkDir
    if (![IO.Directory]::Exists($dir)) { [void][IO.Directory]::CreateDirectory($dir) }
    $Data.time = [datetime]::UtcNow.ToString('o')
    $json = $Data | ConvertTo-Json -Compress
    $target = [IO.Path]::Combine($dir,$Name)
    $tmp = $target + '.tmp'
    [IO.File]::WriteAllText($tmp,$json,[Text.UTF8Encoding]::new($false))
    if ([IO.File]::Exists($target)) { [IO.File]::Delete($target) }
    [IO.File]::Move($tmp,$target)
}

function Read-NKLinkFile([string]$Name) {
    try {
        $target = [IO.Path]::Combine((Get-NKLinkDir),$Name)
        if (![IO.File]::Exists($target)) { return $null }
        $text = [IO.File]::ReadAllText($target)
        try { [IO.File]::Delete($target) } catch { }
        $o = $text | ConvertFrom-Json
        if (!$o -or !$o.time) { return $null }
        $t = if ($o.time -is [datetime]) { $o.time.ToUniversalTime() } else { [datetime]::Parse([string]$o.time, [Globalization.CultureInfo]::InvariantCulture, [Globalization.DateTimeStyles]::RoundtripKind).ToUniversalTime() }
        if (([datetime]::UtcNow - $t).TotalSeconds -gt 60) { return $null }
        return $o
    } catch { return $null }
}

function Export-NKFindAll([string]$Dir) {
    if (!$Dir) { $Dir = [IO.Path]::Combine([Environment]::GetFolderPath('LocalApplicationData'),'NeKan') }
    if (![IO.Directory]::Exists($Dir)) { [void][IO.Directory]::CreateDirectory($Dir) }
    $path = [IO.Path]::Combine($Dir,'FindAll.ps1')
    $text = Get-NKFindAllText
    $same = $false
    if ([IO.File]::Exists($path)) { try { $same = [IO.File]::ReadAllText($path) -ceq $text } catch { } }
    if (!$same) { [IO.File]::WriteAllText($path,$text,[Text.UTF8Encoding]::new($true)) }
    return $path
}

function Test-NKFindAllRunning {
    try {
        $sid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
        $m = $null
        if ([Threading.Mutex]::TryOpenExisting("Local\NeKan.FindAll-$sid",[ref]$m)) { $m.Dispose(); return $true }
        return $false
    } catch { return $false }
}

function New-NKFindAllArguments([string]$Path,[switch]$Minimized) {
    $template = '-NoProfile -STA -Command "$global:NKFFLinked = $true; try { . ([scriptblock]::Create([IO.File]::ReadAllText(''<경로>''))) } catch { Add-Type -AssemblyName System.Windows.Forms; [void][Windows.Forms.MessageBox]::Show(''FindAll을 시작하지 못했습니다.'' + [Environment]::NewLine + $_.Exception.Message, ''FindAll'') }"'
    if ($Minimized) { $template = $template.Replace('-Command "','-Command "$global:NKFFStartMin = $true; ') }
    return $template.Replace('<경로>',$Path.Replace("'","''"))
}

# FindAll 프로세스를 띄우고 창이 뜨는지 감시를 시작한다.
function Start-NKFindAllProcess([switch]$Minimized) {
    $path = Export-NKFindAll
    $exe = [IO.Path]::Combine([string]$env:SystemRoot,'System32\WindowsPowerShell\v1.0\powershell.exe')
    if (!$env:SystemRoot -or ![IO.File]::Exists($exe)) { $exe = 'powershell.exe' }
    $start = [Diagnostics.ProcessStartInfo]::new()
    $start.FileName = $exe
    $start.Arguments = New-NKFindAllArguments $path -Minimized:$Minimized
    $start.UseShellExecute = $false
    $start.CreateNoWindow = $true
    $start.WorkingDirectory = [Environment]::GetFolderPath('UserProfile')
    $process = [Diagnostics.Process]::Start($start)
    if ($script:NKFindAllProc) { try { $script:NKFindAllProc.Dispose() } catch { } }
    $script:NKFindAllProc = $process
    $script:NKFindAllWatchAt = [datetime]::UtcNow
}

function Stop-NKFindAllWatch {
    $script:NKFindAllWatchAt = $null
    if ($script:NKFindAllProc) { try { $script:NKFindAllProc.Dispose() } catch { } }
    $script:NKFindAllProc = $null
}

# FindAll 을 띄운 뒤 창이 뜨는지(잠금이 생기는지) 지켜보고, 바로 끝나거나 15초 안에 안 뜨면 알린다.
function Watch-NKFindAllStart {
    if (!$script:NKFindAllWatchAt) { return }
    try {
        if (Test-NKFindAllRunning) { Stop-NKFindAllWatch; return }
        if ($script:NKFindAllProc -and $script:NKFindAllProc.HasExited) {
            Stop-NKFindAllWatch
            Set-NKNotice 'FindAll이 시작되자마자 끝났습니다. 보안 정책으로 막혔을 수 있습니다. %LOCALAPPDATA%\NeKan\FindAll.ps1 을 오른쪽 클릭 → PowerShell에서 실행으로 띄워 오류 문구를 확인하세요.'
            return
        }
        if (([datetime]::UtcNow - $script:NKFindAllWatchAt).TotalSeconds -ge 15) {
            Stop-NKFindAllWatch
            Set-NKNotice 'FindAll 창이 15초 안에 뜨지 않았습니다. 보안 정책으로 막혔을 수 있습니다. %LOCALAPPDATA%\NeKan\FindAll.ps1 을 오른쪽 클릭 → PowerShell에서 실행으로 띄워 보세요.'
        }
    } catch { }
}

# 네칸과 함께 FindAll 을 최소화 상태로 띄운다(이미 떠 있거나 여는 중이면 아무것도 안 함).
function Start-NKFindAllBackground {
    try {
        if ((Test-NKFindAllRunning) -or $script:NKFindAllWatchAt) { return }
        Start-NKFindAllProcess -Minimized
        Set-NKNotice 'FindAll을 최소화 상태로 함께 열었습니다. 열려 있는 동안 색인을 새로 고칩니다.'
    } catch { Set-NKNotice "FindAll 함께 열기 실패  $($_.Exception.Message)" }
}

function Set-NKFindAllAtStart([bool]$On) {
    $script:NKSession.FindAllAtStart = $On
    Set-NKDirty
    if ($On) {
        Start-NKFindAllBackground
        Set-NKNotice '이제 네칸을 켤 때 FindAll도 최소화 상태로 함께 열립니다.'
    } else {
        Set-NKNotice '네칸을 켤 때 FindAll을 함께 열지 않습니다. (이미 열린 FindAll 창은 그대로입니다)'
    }
}

function Open-NKFindAll([string]$Query,[string]$Folder) {
    Write-NKLinkFile 'to-findall.json' @{ query = $Query; folder = $Folder }
    if (Test-NKFindAllRunning) {
        try { Add-Type -AssemblyName Microsoft.VisualBasic; [void][Microsoft.VisualBasic.Interaction]::AppActivate('findall vF9') } catch { }
        Set-NKNotice 'FindAll 창으로 검색어를 보냈습니다.'
        return
    }
    if ($script:NKFindAllWatchAt) {
        Set-NKNotice 'FindAll 창을 여는 중입니다. 잠시만 기다리세요.'
        return
    }
    Start-NKFindAllProcess
    Set-NKNotice 'FindAll 창을 여는 중입니다. 처음에는 몇 초 걸리고, 색인이 없으면 창이 열린 동안 배경에서 만듭니다.'
}

function Open-NKPickedPath([int]$Index,[string]$Path,[bool]$IsDir) {
    $path = ConvertTo-NKPath $Path
    if ($IsDir) {
        Navigate-NK $Index $path
    } else {
        $parent = Get-NKParent $path
        if (!$parent) { throw '선택한 파일의 상위 폴더가 없습니다.' }
        Navigate-NK $Index $parent Go $path
    }
}

function Receive-NKLinkRequest {
    $now = [datetime]::UtcNow
    if ($script:NKLinkCheckAt -and $script:NKLinkCheckAt -gt $now) { return }
    $script:NKLinkCheckAt = $now.AddMilliseconds(300)
    Watch-NKFindAllStart
    $r = Read-NKLinkFile 'to-nekan.json'
    if (!$r) { return }
    $form = $script:NKForm
    if ($form) {
        if ($form.WindowState -eq 'Minimized') { $form.WindowState = 'Normal' }
        $form.TopMost = $true; $form.TopMost = $false
        $form.Activate()
    }
    Open-NKPickedPath $script:NKSession.Active ([string]$r.path) ([bool]$r.isDir)
    Set-NKNotice "FindAll에서 보낸 위치: $($r.path)"
}

# Controller.ps1
$script:NKAllowFolderLinks = $true
$script:NKAddrClick = $null

function Open-NKFolderLink {
    param([int]$Index, [string]$LinkPath)
    if (!$script:NKAllowFolderLinks) { throw '바로가기 열기가 비활성화되어 있습니다.' }
    $shell = $link = $null
    $args0 = $raw = ''
    try {
        if ($LinkPath -notmatch '\.lnk\z' -or (ConvertTo-NKPath $LinkPath) -cne $LinkPath -or
            ![IO.File]::Exists($LinkPath)) { throw '잘못된 바로가기' }
        $shell = New-Object -ComObject WScript.Shell -ErrorAction Stop
        $link = $shell.CreateShortcut($LinkPath)
        $args0 = [string]$link.Arguments
        $raw = [string]$link.TargetPath
    } catch {
        throw '바로가기를 읽을 수 없습니다.'
    } finally {
        if ($link) { [void][Runtime.InteropServices.Marshal]::ReleaseComObject($link) }
        if ($shell) { [void][Runtime.InteropServices.Marshal]::ReleaseComObject($shell) }
    }
    $hint = ' 필요하면 오른쪽 클릭 → 탐색기에서 위치 열기로 Windows에서 여세요.'
    if (!$raw.Trim()) { throw ('대상 경로가 없는 특수 바로가기(설치 프로그램·제어판 등)는 네칸에서 열지 않습니다.' + $hint) }
    # 대상 경로는 대소문자·끝의 \ 차이를 정리해서 쓴다(드라이브 전체 경로나 \\서버\공유 경로만 허용).
    try { $target = ConvertTo-NKPath $raw } catch { throw ('바로가기 대상 경로를 읽을 수 없습니다: ' + $raw + '.' + $hint) }
    if ([IO.Directory]::Exists($target)) {
        if ($args0) { throw ('실행 인수가 붙은 바로가기는 네칸에서 열지 않습니다.' + $hint) }
        Navigate-NK $Index $target
        return
    }
    if (![IO.File]::Exists($target)) { throw ('바로가기 대상이 없습니다: ' + $target) }
    if ($args0 -or !(Test-NKDocument $target)) {
        throw ('프로그램이나 실행 인수가 있는 바로가기는 보안상 네칸에서 실행하지 않습니다.' + $hint)
    }
    # 문서·이미지 바로가기는 대상 문서를 연다(일반 열기와 같은 검사).
    Invoke-NKAction Open @($target) (Get-NKParent $target)
}

function Show-NKInExplorer {
    param([string]$Path, [switch]$Inside)
    $p = ConvertTo-NKPath $Path
    $isDir = [IO.Directory]::Exists($p)
    if (!$isDir -and ![IO.File]::Exists($p)) { throw ('항목을 찾을 수 없습니다: ' + $p) }
    if (($Inside -and $isDir) -or !(Get-NKParent $p)) {
        $shell = New-Object -ComObject Shell.Application
        $shell.Explore($p)
        return
    }
    # 부모 폴더를 열고 그 항목을 선택해 보여 준다.
    [void][Diagnostics.Process]::Start('explorer.exe', ('/select,"' + $p + '"'))
}

function Get-NKCurrentTab {
    param([int]$Index)
    $pane = $script:NKSession.Panes[$Index]
    return $pane.Tabs[$pane.Selected]
}

function Set-NKDirty {
    $script:NKSaveAt = [datetime]::UtcNow.AddMilliseconds(750)
}

function Request-NKRefresh {
    $script:NKRefreshAt = [datetime]::UtcNow.AddMilliseconds(500)
}

function Set-NKActive {
    param([int]$Index)
    if ($script:NKRendering -or !(Test-NKPaneVisible $Index)) { return }
    $old = $script:NKSession.Active
    if ($old -eq $Index) { return }
    $script:NKSession.Active = $Index
    Set-NKDirty
    Update-NKHeader $old
    Update-NKHeader $Index
    if ($script:NKResults.ContainsKey($Index)) { $script:NKViews[$Index].Back.Enabled = $true }
    try { Sync-NKTreesForPane $Index } catch { }
}

# 입력 순서와 포커스를 기억해 늦게 끝난 검색이 새 입력을 방해하지 않게 한다.
$script:NKResultCache = [ordered]@{}
$script:NKEditSerial = 0
$script:NKQueryEdited = 0
$script:NKQueryTabId = $null
$script:NKFilterEdited = @{}
$script:NKFocusSerial = 0
$script:NKClosedPath = @{}

function Get-NKSearchText {
    param([int]$Index)
    if ($script:NKQuery.Focused) { return [string]$script:NKQuery.Text }
    $filter = $script:NKViews[$Index].Filter
    $text = [string]$filter.Text
    if ($text.Trim() -and ($filter.Focused -or $script:NKFilterEdited[$Index] -gt $script:NKQueryEdited)) {
        return $text
    }
    if ($script:NKResults.ContainsKey($Index) -and $script:NKQueryTabId -ne (Get-NKCurrentTab $Index).Id) {
        return [string]$script:NKResults[$Index]
    }
    $text = [string]$script:NKQuery.Text
    if ($text.Trim()) { return $text }
    return [string]$script:NKResults[$Index]
}

function Invoke-NKSearchInput {
    param($Action, [int]$Index)
    $text = Get-NKSearchText $Index
    if ($Action -in 'Full','Windows') {
        Invoke-NKExternalSearch $Action $Index $text (Get-NKCurrentTab $Index).Path
        return
    }
    $mode = if ($Action -in 'LocalQuery','LocalFind') { 'Local' } else { 'Search' }
    Set-NKSearchMode $mode
    if ($script:NKQuery.Text -cne $text) { $script:NKQuery.Text = $text }
    [void]$script:NKQuery.Focus()
    if (!$text.Trim() -or $Action -in 'Query','LocalQuery') {
        $script:NKQuery.SelectAll()
    } else {
        Navigate-NK $Index $text.Trim() $mode
    }
}

function Exit-NKSearch {
    param([int]$Index)
    $v = $script:NKViews[$Index]
    if ($script:NKPending[$Index].Mode -in 'Search','Local') {
        $script:NKPending.Remove($Index)
        Stop-NKJob "pane$Index"
        $v.Status.Text = '검색을 취소했습니다.'
    } elseif ($v.Filter.Text) {
        $v.Filter.Clear()
    } elseif ($script:NKResults.ContainsKey($Index)) {
        Navigate-NK $Index (Get-NKCurrentTab $Index).Path
        [void]$v.List.Focus()
    } else {
        if ($v.Address.Focused) { $v.Address.Text = (Get-NKCurrentTab $Index).Path }
        [void]$v.List.Focus()
    }
}

function Navigate-NK {
    param([int]$Index, [string]$Path, $Mode = 'Go', $SelectPath = '')
    $tab = Get-NKCurrentTab $Index
    $view = $script:NKViews[$Index]
    $worker = $script:NKFolderWorker
    if ($Mode -eq 'Local') {
        $worker = $script:NKLocalWorker
        $arguments = @($tab.Path, $Path)
    } elseif ($Mode -eq 'Search') {
        $worker = $script:NKSearchWorker
        $arguments = @($Path, '')
    } else {
        $Path = ConvertTo-NKPath $Path
        $arguments = @($Path)
    }
    $request = [pscustomobject]@{
        Index = $Index; TabId = $tab.Id; Path = $Path; Mode = $Mode; SelectPath = $SelectPath
        Address = $view.Address.Text; Filter = $view.Filter.Text; Query = $script:NKQuery.Text
        FocusSerial = $script:NKFocusSerial; EditSerial = $script:NKEditSerial
        InputFocused = ($script:NKQuery.Focused -or $view.List.Focused)
    }
    Start-NKJob "pane$Index" $worker $arguments $request
    $script:NKPending[$Index] = $request
    $view.Status.Text = "조회 중…  $Path"
}

function Complete-NKNavigation {
    param($Job)
    $req = $Job.Context
    $i = $req.Index
    $tab = Get-NKCurrentTab $i
    if ($req.TabId -ne $tab.Id -or $script:NKPending[$i] -ne $req) { return }
    $script:NKPending.Remove($i)
    if ($script:NKLabelEditing -and $req.Mode -eq 'Refresh') { Request-NKRefresh; return }
    $v = $script:NKViews[$i]
    $result = $Job.Result
    if (!$result.Ok) {
        $v.Status.Text = $result.Message
        Set-NKNotice $result.Message
        if (!$v.Address.Focused -and $req.Address -ceq $v.Address.Text) { $v.Address.Text = $tab.Path }
        try { Sync-NKTreesForPane $i } catch { }
        return
    }
    $message = $result.Message
    $isSearch = $req.Mode -in 'Search','Local'
    if ($isSearch) {
        $script:NKResults[$i] = $req.Path
        $label = if ($req.Mode -eq 'Local') { '하위 포함' } else { 'FindAll' }
        $message = "$label · $($req.Path)   $message"
    } else {
        $script:NKResults.Remove($i)
        if ($tab.Path -ne $req.Path) {
            switch ($req.Mode) {
                Back { $tab.Forward.Push($tab.Path); [void]$tab.Back.Pop() }
                Forward { $tab.Back.Push($tab.Path); [void]$tab.Forward.Pop() }
                default { $tab.Back.Push($tab.Path); $tab.Forward.Clear() }
            }
            $tab.Path = $req.Path
            Set-NKDirty
        }
    }
    $focusResult = $isSearch -and $script:NKSession.Active -eq $i -and $req.InputFocused -and
        ($script:NKQuery.Focused -or $v.List.Focused) -and $req.FocusSerial -eq $script:NKFocusSerial -and
        $req.EditSerial -eq $script:NKEditSerial -and $req.Query -ceq $script:NKQuery.Text -and
        $req.Filter -ceq $v.Filter.Text -and !$v.Filter.Focused -and !$v.Address.Focused
    if ($req.Mode -ne 'Refresh') {
        if (!$v.Filter.Focused -and $v.Filter.Text -ceq $req.Filter) { $v.Filter.Clear() }
        if (!$isSearch) {
            $draft = $v.Address.Text
            $preserve = $v.Address.Focused -or $draft -cne $req.Address
            Update-NKHeader $i
            if ($preserve) { $v.Address.Text = $draft }
        }
    }
    if ($isSearch) { $v.Back.Enabled = $true }
    Show-NKRows $i $result.Rows $message
    if ($focusResult -and $v.List.Items.Count) {
        $first = $v.List.Items[0]
        $first.Selected = $true
        $first.Focused = $true
        [void]$v.List.Focus()
    }
    if (!$isSearch) {
        try { Sync-NKTreesForPane $i @(foreach ($row in $result.Rows) { if ($row.IsDir) { $row.Name } }) }
        catch { Set-NKNotice "폴더 트리 · $($_.Exception.Message)" }
    }
    Select-NKRow $v $req.SelectPath
    $after = $script:NKRenameAfter
    if ($after -and !$isSearch -and $i -eq $script:NKSession.Active) {
        if ($after.Until -lt [datetime]::UtcNow) { $script:NKRenameAfter = $null }
        elseif ((Get-NKParent $after.Path) -eq $tab.Path) {
            $script:NKRenameAfter = $null
            $v.List.SelectedItems.Clear()
            Select-NKRow $v $after.Path
            if ($v.List.SelectedItems.Count -eq 1) { Start-NKRename $i }
        }
    }

}

function Select-NKRow {
    param($View, $Path)
    if (!$Path) { return }
    foreach ($item in $View.List.Items) {
        if ($item.Tag.FullPath -eq $Path) {
            $item.Selected = $true
            $item.Focused = $true
            $item.EnsureVisible()
            break
        }
    }
}

# 화면에서 벗어난 결과만 최대 8개 보관한다. 복원할 때 캐시에서 꺼낸다.
function Save-NKSearchView {
    param([int]$Index)
    if (!$script:NKResults.ContainsKey($Index)) { return }
    $tab = Get-NKCurrentTab $Index
    $v = $script:NKViews[$Index]
    $selection = if ($v.List.SelectedItems.Count) { $v.List.SelectedItems[0].Tag.FullPath }
    $script:NKResultCache[$tab.Id] = @{
        Path = $tab.Path; Query = $script:NKResults[$Index]; Rows = $v.Rows
        Message = $v.Message; Filter = $v.Filter.Text; Selected = $selection
    }
    if ($script:NKResultCache.Count -gt 8) { $script:NKResultCache.RemoveAt(0) }
}

function Select-NKTab {
    param([int]$Index, [int]$Position, $SelectPath = '')
    $pane = $script:NKSession.Panes[$Index]
    if ($Position -lt 0 -or $Position -ge $pane.Tabs.Count) { return }
    if ($pane.Selected -ne $Position) { Save-NKSearchView $Index }
    $pane.Selected = $Position
    Set-NKDirty
    $script:NKResults.Remove($Index)
    $v = $script:NKViews[$Index]
    $tab = $pane.Tabs[$Position]
    $cached = $script:NKResultCache[$tab.Id]
    $script:NKResultCache.Remove($tab.Id)
    $v.Filter.Clear()
    Update-NKHeader $Index
    try { Sync-NKTreesForPane $Index } catch { }
    if ($cached -and $cached.Path -eq $tab.Path -and !$SelectPath) {
        $script:NKPending.Remove($Index)
        Stop-NKJob "pane$Index"
        $script:NKResults[$Index] = $cached.Query
        $v.Back.Enabled = $true
        if ($cached.Filter) { $v.Filter.Text = $cached.Filter }
        # 복원한 필터는 새 입력으로 간주하지 않는다.
        $script:NKFilterEdited.Remove($Index)
        if ($script:NKQueryTabId -eq $tab.Id) { $script:NKQueryTabId = $null }
        Show-NKRows $Index $cached.Rows $cached.Message
        Select-NKRow $v $cached.Selected
        return
    }
    Show-NKRows $Index @() ''
    Navigate-NK $Index $pane.Tabs[$Position].Path Go $SelectPath
}

function Open-NKTab {
    param([int]$Index, [string]$Path, $SelectPath = '', $OriginId = $null)
    $pane = $script:NKSession.Panes[$Index]
    if (!$Path) { $Path = $pane.Tabs[$pane.Selected].Path }
    $newTab = New-NKTab $Path
    if ($OriginId) { $newTab | Add-Member NoteProperty OriginId $OriginId }
    $pos = $pane.Tabs.Add($newTab)
    Select-NKTab $Index $pos $SelectPath
}

$script:NKNewTabLabels = [ordered]@{ Current='현재 폴더'; Home='사용자 폴더'; Desktop='바탕 화면'; Documents='문서'; Custom='지정 폴더' }

function Get-NKNewTabPath([int]$Index) {
    $s = $script:NKSession
    $path = switch ($s.NewTab) {
        'Home' { [Environment]::GetFolderPath('UserProfile') }
        'Desktop' { [Environment]::GetFolderPath('DesktopDirectory') }
        'Documents' { [Environment]::GetFolderPath('MyDocuments') }
        'Custom' { $s.NewTabPath }
        default { $null }
    }
    if ($path) { try { return ConvertTo-NKPath $path } catch { } }
    return (Get-NKCurrentTab $Index).Path
}

function Open-NKNewTab([int]$Index) { Open-NKTab $Index (Get-NKNewTabPath $Index) }

function Set-NKNewTabMode([string]$Mode) {
    $s = $script:NKSession
    if ($Mode -eq 'Custom' -and !$s.NewTabPath) { $Mode = 'Pick' }
    if ($Mode -eq 'Pick') {
        $picker = [Windows.Forms.FolderBrowserDialog]::new()
        try {
            $picker.Description = '새 탭에 보여줄 폴더'
            if ($s.NewTabPath) { $picker.SelectedPath = $s.NewTabPath }
            if ($picker.ShowDialog($script:NKForm) -ne 'OK') { return }
            $s.NewTabPath = ConvertTo-NKPath $picker.SelectedPath
        } finally { $picker.Dispose() }
        $Mode = 'Custom'
    }
    if (!$script:NKNewTabLabels.Contains($Mode)) { return }
    $s.NewTab = $Mode
    Set-NKDirty
    $label = $script:NKNewTabLabels[$Mode]
    if ($Mode -eq 'Custom') { $label += "  $($s.NewTabPath)" }
    Set-NKNotice "새 탭에 보여줄 폴더: $label"
}

function Close-NKTab {
    param([int]$Index, [int]$Position)
    $pane = $script:NKSession.Panes[$Index]
    if ($pane.Tabs.Count -le 1) { return }
    $script:NKResultCache.Remove($pane.Tabs[$Position].Id)
    if ($Position -eq $pane.Selected) { $script:NKResults.Remove($Index) }
    $script:NKClosedPath[$Index] = $pane.Tabs[$Position].Path
    $originId = $pane.Tabs[$Position].OriginId
    $pane.Tabs.RemoveAt($Position)
    if ($Position -eq $pane.Selected) {
        $returnTo = [Math]::Min($Position, $pane.Tabs.Count - 1)
        if ($originId) {
            for ($n = 0; $n -lt $pane.Tabs.Count; $n++) {
                if ($pane.Tabs[$n].Id -eq $originId) { $returnTo = $n; break }
            }
        }
        Select-NKTab $Index $returnTo
    } else {
        if ($Position -lt $pane.Selected) { $pane.Selected-- }
        Set-NKDirty
        Update-NKHeader $Index
    }
}

function Switch-NKLayout {
    param([string]$Layout)
    if ($Layout -eq $script:NKSession.Layout) { [void]$script:NKViews[$script:NKSession.Active].List.Focus(); return }
    $oldLayout = $script:NKSession.Layout
    $oldVisible = @(Get-NKVisiblePanes)
    Set-NKSessionLayout $script:NKSession $Layout
    $script:NKSession.Active = Get-NKPaneAtSamePlace $oldLayout $script:NKSession.Layout $script:NKSession.Active
    Set-NKDirty
    $script:NKRendering = $true
    try { Set-NKLayout } finally { $script:NKRendering = $false }
    foreach ($i in (Get-NKVisiblePanes)) {
        if ($oldVisible -notcontains $i -and !$script:NKResults.ContainsKey($i)) { Select-NKTab $i $script:NKSession.Panes[$i].Selected }
        else { Update-NKHeader $i }
    }
    foreach ($i in $oldVisible) { if (!(Test-NKPaneVisible $i)) { Update-NKHeader $i } }
    try { Sync-NKTreesForPane $script:NKSession.Active } catch { }
    [void]$script:NKViews[$script:NKSession.Active].List.Focus()
}

function Show-NKLayoutMenu([int]$Count = 0, $Anchor) {
    $menu = [Windows.Forms.ContextMenuStrip]::new()
    try {
        $menu.ImageList = $script:NKLayoutImages
        $group = 0
        foreach ($l in $script:NKLayouts.Values) {
            if ($Count -and $l.Count -ne $Count) { continue }
            if ($group -and $l.Count -ne $group) { [void]$menu.Items.Add([Windows.Forms.ToolStripSeparator]::new()) }
            $group = $l.Count
            $item = [Windows.Forms.ToolStripMenuItem]::new("$($l.Count)칸 · $($l.Name)")
            $item.ImageKey = $l.Id
            $item.Tag = $l.Id
            $item.Checked = ($l.Id -eq $script:NKSession.Layout)
            $item.add_Click({ try { Switch-NKLayout $this.Tag } catch { Set-NKNotice $_.Exception.Message } })
            [void]$menu.Items.Add($item)
        }
        [void]$menu.Items.Add([Windows.Forms.ToolStripSeparator]::new())
        $reset = [Windows.Forms.ToolStripMenuItem]::new('현재 배치 칸 크기 균등하게')
        $reset.Enabled = $script:NKSession.Splits.ContainsKey($script:NKSession.Layout)
        $reset.add_Click({ try { Reset-NKSplitRatios } catch { Set-NKNotice $_.Exception.Message } })
        [void]$menu.Items.Add($reset)
        $menu.Add_Closed({ param($sender,$eventArgs) $script:NKForm.BeginInvoke([Delegate]::CreateDelegate([Action],$sender,'Dispose')) | Out-Null })
        $menu.Show($Anchor, [Drawing.Point]::new(0, $Anchor.Height))
    } catch { $menu.Dispose(); Set-NKNotice $_.Exception.Message }
}

function Invoke-NKCommand {
    param($Action, [int]$Index = $script:NKSession.Active, $ClickedRow = $null)
    $v = $script:NKViews[$Index]
    $pane = $script:NKSession.Panes[$Index]
    $tab = Get-NKCurrentTab $Index
    $dir = $tab.Path
    $search = $script:NKResults.ContainsKey($Index)
    [string[]]$paths = @(foreach ($item in $v.List.SelectedItems) { $item.Tag.FullPath })
    switch ($Action) {
        Back {
            if ($search) { Navigate-NK $Index $dir }
            elseif ($tab.Back.Count) { Navigate-NK $Index $tab.Back.Peek() Back }
        }
        Forward { if ($tab.Forward.Count) { Navigate-NK $Index $tab.Forward.Peek() Forward } }
        Up {
            $parent = Get-NKParent $dir
            if ($parent) { Navigate-NK $Index $parent Go $dir }
        }
        Refresh {
            if ($search) { Navigate-NK $Index $dir }
            else { Navigate-NK $Index $dir Refresh }
        }
        { $_ -in 'Find','LocalFind','Query','LocalQuery','Full','Windows' } { Invoke-NKSearchInput $Action $Index }
        Filter { [void]$v.Filter.Focus(); $v.Filter.SelectAll() }
        Escape { Exit-NKSearch $Index }
        Rename { Start-NKRename $Index }
        AddTab { Open-NKNewTab $Index }
        Reopen {
            if ($script:NKClosedPath.ContainsKey($Index)) {
                Open-NKTab $Index $script:NKClosedPath[$Index]
                $script:NKClosedPath.Remove($Index)
            } else { Set-NKNotice '이 칸에서 최근에 닫은 탭이 없습니다.' }
        }
        CloseTab { Close-NKTab $Index $pane.Selected }
        Next { Select-NKTab $Index (($pane.Selected + 1) % $pane.Tabs.Count) }
        Prev { Select-NKTab $Index (($pane.Selected + $pane.Tabs.Count - 1) % $pane.Tabs.Count) }
        Address { [void]$v.Address.Focus(); $v.Address.SelectAll() }
        SelectAll {
            $v.List.BeginUpdate()
            try { foreach ($item in $v.List.Items) { $item.Selected = $true } }
            finally { $v.List.EndUpdate() }
        }
        { $_ -in 'Favorites','MultiOpen','View','Tree','Help' } { Invoke-NKExtra $Action $Index $paths }
        default {
            if ($script:NKPending.ContainsKey($Index)) { throw '조회 완료 후 다시 시도하세요.' }
            if ($Action -in 'ExploreItem','Reveal') {
                if (!$paths.Count) {
                    if ($search) { throw '항목을 선택하세요.' }
                    Show-NKInExplorer $dir -Inside
                } else { Show-NKInExplorer $paths[0] -Inside:($Action -eq 'ExploreItem') }
                return
            }
            if ($search -and $Action -in 'Paste','NewFolder','Explorer','Delete','Cut','Rename','MoveTo') { throw '먼저 대상 폴더를 여세요.' }
            if ($Action -in 'Open','OpenTab','Locate') {
                if (!$paths.Count) { return }
                $row = if ($ClickedRow) { $ClickedRow } else { $v.List.SelectedItems[0].Tag }
                if ($Action -eq 'OpenTab') {
                    if ($row.IsDir) { Open-NKTab $Index $row.FullPath -OriginId $tab.Id }
                    else { Open-NKTab $Index (Get-NKParent $row.FullPath) $row.FullPath -OriginId $tab.Id }
                } elseif ($Action -eq 'Locate' -or ($search -and !$row.IsDir)) {
                    Navigate-NK $Index (Get-NKParent $row.FullPath) Go $row.FullPath
                } elseif ($row.IsDir) {
                    Navigate-NK $Index $row.FullPath
                } elseif ($row.FullPath -match '\.lnk\z') {
                    if (!$ClickedRow) { throw '바로가기는 더블클릭으로 여세요.' }
                    Open-NKFolderLink $Index $row.FullPath
                } else { Invoke-NKAction Open @($row.FullPath) $dir }
                return
            }
            if ($Action -in 'CopyTo','MoveTo') { Invoke-NKExtra $Action $Index $paths; return }
            if ($Action -in 'Paste','NewFolder','Explorer') { $paths = @() }
            elseif (!$paths.Count) {
                if ($Action -in 'Properties','CopyPath' -and !$search) { $paths = @($dir) }
                else { throw '목록에서 항목을 선택하세요.' }
            }
            Invoke-NKAction $Action $paths $dir
            if ($Action -eq 'NewFolder' -and $script:NKRenameAfter) { Navigate-NK $Index $dir Refresh }

        }
    }
}

function Invoke-NKKey {
    param($KeyEvent)
    if ($script:NKLabelEditing) { return }
    $i = $script:NKSession.Active
    $v = $script:NKViews[$i]
    $code = $KeyEvent.KeyCode.ToString()
    if ($code -eq 'Return') { $code = 'Enter' }
    $action = $null
    if ($KeyEvent.Control -and !$KeyEvent.Alt) {
        if ($KeyEvent.Shift) { $action = @{ Tab='Prev'; N='NewFolder'; F='LocalQuery'; E='Windows'; T='Reopen'; C='CopyPath' }[$code] }
        else { $action = @{ T='AddTab'; W='CloseTab'; Tab='Next'; L='Address'; F='Query' }[$code] }
    } elseif ($KeyEvent.Alt -and !$KeyEvent.Control) {
        $action = @{ Left='Back'; Right='Forward'; Up='Up'; D='Address' }[$code]
        if ($code -eq 'Enter' -and $v.List.Focused) { $action = 'Properties' }
        if ($code -match '^(?:D|NumPad)([1-4])$') {
            $target = [int]$Matches[1] - 1
            if (Test-NKPaneVisible $target) { $action = 'Pane' }
        }
    } elseif ($code -eq 'F6') {
        $visible = @(Get-NKVisiblePanes)
        $target = $visible[0]
        foreach ($p in $visible) { if ($p -gt $i) { $target = $p; break } }
        $action = 'Pane'
    } elseif ($code -eq 'F1') { $action = 'Help' }
    elseif ($code -eq 'F5') { $action = 'Refresh' }
    elseif ($code -eq 'F3') { $action = 'Filter' }
    elseif ($code -eq 'F4') { $action = 'Full' }
    elseif ($code -eq 'Escape') { $action = 'Escape' }
    elseif ($code -eq 'Enter') {
        if ($script:NKQuery.Focused) {
            $action = if ($script:NKSearchMode -eq 'Local') { 'LocalFind' } else { 'Find' }
        }
        elseif ($v.Address.Focused) { $action = 'Go' }
        elseif ($v.Filter.Focused) { $action = 'FocusList' }
    }
    if (!$action -and $v.List.Focused -and !$KeyEvent.Alt -and !$KeyEvent.Shift) {
        if ($KeyEvent.Control) {
            $action = @{ C='Copy'; X='Cut'; V='Paste'; A='SelectAll'; Enter='OpenTab' }[$code]
        } else {
            $action = @{ Enter='Open'; F2='Rename'; Delete='Delete'; Back='Up' }[$code]
        }
    }
    if (!$action) { return }
    $KeyEvent.SuppressKeyPress = $true
    switch ($action) {
        Pane { Set-NKActive $target; [void]$script:NKViews[$target].List.Focus() }
        Go { Navigate-NK $i $v.Address.Text; [void]$v.List.Focus() }
        FocusList {
            if ($v.FilterTimer.Enabled) { Show-NKRows $i $v.Rows $v.Message }
            if ($v.List.Items.Count -and !$v.List.SelectedItems.Count) {
                $v.List.Items[0].Selected = $true
                $v.List.Items[0].Focused = $true
            }
            [void]$v.List.Focus()
        }
        default { Invoke-NKCommand $action $i }
    }
}

function New-NKListMenu {
    $menu = [Windows.Forms.ContextMenuStrip]::new()
    $entries = [ordered]@{
        Open='열기'; OpenTab='새 탭에서 열기'; Locate='위치 열기'
        ExploreItem='탐색기에서 열기'; Reveal='탐색기에서 위치 열기'; Copy='복사'; Cut='잘라내기'
        Paste='붙여넣기'; CopyTo='다른 패널로 복사'; MoveTo='다른 패널로 이동'; CopyPath='경로 복사'
        NewFolder='새 폴더'; Rename='이름 바꾸기'; Delete='삭제'; Properties='속성'; Refresh='새로 고침'
    }
    foreach ($key in $entries.Keys) {
        $item = $menu.Items.Add($entries[$key])
        $item.Tag = $key
        $item.add_Click({ try { Invoke-NKCommand $this.Tag } catch { Set-NKNotice $_.Exception.Message } })
    }
    $menu.add_Opening({
        param($sender,$e)
        try {
            $list = $sender.SourceControl
            if ($list -isnot [Windows.Forms.ListView] -or $list.View -ne 'Details') { return }
            $pt = $list.PointToClient([Windows.Forms.Cursor]::Position)
            if ($pt.Y -lt 0 -or $pt.Y -ge (Get-NKHeaderHeight $list)) { return }
            $e.Cancel = $true
            $script:NKColumnMenuIndex = Get-NKControlIndex $list
            Set-NKActive $script:NKColumnMenuIndex
            # 열리던 메뉴의 처리 중에 다른 메뉴를 띄우지 않도록 한 박자 미룬다.
            [void]$script:NKForm.BeginInvoke([Action]{
                try { Invoke-NKExtra Columns $script:NKColumnMenuIndex @() } catch { Set-NKNotice $_.Exception.Message }
            })
        } catch { Set-NKNotice $_.Exception.Message }
    })
    return $menu
}

function Get-NKControlIndex {
    param($Control)
    foreach ($v in $script:NKViews) {
        if ($v.Root -eq $Control -or $v.Root.Contains($Control)) { return $v.Index }
    }
    throw '패널을 찾지 못했습니다.'
}

function Connect-NKPane {
    param($View)
    $View.Filter.add_TextChanged({
        $script:NKEditSerial++
        $script:NKFilterEdited[$this.Tag] = $script:NKEditSerial
    })
    $View.List.add_Leave({ $script:NKFocusSerial++ })
    # 주소창: 들어올 때 전체 선택. 클릭으로 들어온 경우 마우스를 뗄 때 한 번 더 전체 선택한다
    # (끌어서 일부를 고른 경우와 두 번째 클릭부터는 그대로 둔다).
    $View.Address.add_GotFocus({ $this.SelectAll(); $script:NKAddrClick = $this })
    $View.Address.add_MouseUp({
        if ($script:NKAddrClick -ne $this) { return }
        $script:NKAddrClick = $null
        if ($this.SelectionLength -eq 0) { $this.SelectAll() }
    })
    $View.Address.add_Leave({ $script:NKAddrClick = $null })
    foreach ($control in @($View.Root,$View.List,$View.Address,$View.Filter,$View.Tabs,$View.TreeInfo.Tree)) {
        $control.add_Enter({
            try { Set-NKActive (Get-NKControlIndex $this) } catch { Set-NKNotice $_.Exception.Message }
        })
    }
    foreach ($name in 'Back','Forward','Up','Refresh','AddTab','CloseTab') {
        $View.$name.Tag = $name
        $View.$name.add_Click({
            try {
                $index = Get-NKControlIndex $this
                Set-NKActive $index
                Invoke-NKCommand $this.Tag $index
            } catch { Set-NKNotice $_.Exception.Message }
        })
    }
    $View.AddTab.add_MouseUp({
        param($sender,$e)
        if ($e.Button -ne 'Right') { return }
        try {
            $index = Get-NKControlIndex $sender
            Set-NKActive $index
            Invoke-NKExtra NewTabMenu $index @()
        } catch { Set-NKNotice $_.Exception.Message }
    })
    foreach ($tb in $View.PaneTools) {
        $tb.add_Click({
            try {
                $index = Get-NKControlIndex $this
                Set-NKActive $index
                if ($this.Tag -eq 'More') {
                    $script:NKListMenu.Show($this, [Drawing.Point]::new(0, $this.Height))
                } else {
                    [void]$script:NKViews[$index].List.Focus()
                    Invoke-NKCommand $this.Tag $index
                }
            } catch { Set-NKNotice $_.Exception.Message }
        })
    }

    $View.Tabs.add_SelectedIndexChanged({
        if ($script:NKRendering -or $this.SelectedIndex -lt 0) { return }
        try {
            $index = Get-NKControlIndex $this
            $pos = $this.SelectedIndex
            Set-NKActive $index
            Select-NKTab $index $pos
        } catch { Set-NKNotice $_.Exception.Message }
    })
    $View.Tabs.add_MouseDown({
        param($sender,$e)
        try {
            $index = Get-NKControlIndex $sender
            Set-NKActive $index
            $hit = -1
            for ($n=0; $n -lt $sender.TabCount; $n++) {
                if ($sender.GetTabRect($n).Contains($e.Location)) { $hit = $n; break }
            }
            if ($hit -ge 0) {
                if ($e.Button -eq 'Middle') { Close-NKTab $index $hit }
                return
            }
            # 탭 머리글 줄 높이 안의 빈 곳만 (아래쪽 몇 픽셀의 탭 페이지 영역은 제외)
            if ($sender.TabCount -gt 0 -and $e.Y -gt $sender.GetTabRect(0).Bottom + 2) { return }
            if ($e.Button -eq 'Left') { Invoke-NKCommand AddTab $index }
            elseif ($e.Button -eq 'Right') { Invoke-NKExtra NewTabMenu $index @() }
        } catch { Set-NKNotice $_.Exception.Message }
    })
    # Windows 탭 컨트롤은 탭이 없는 빈 곳의 클릭을 자기가 받지 않고 아래(부모 패널)로 넘긴다.
    # 그래서 탭 줄 빈 곳 클릭은 부모 패널에서 받아, 그 위치가 탭 줄 안이면 새 탭을 연다.
    $View.Tabs.Parent.add_MouseDown({
        param($sender,$e)
        try {
            $tabs = $null
            foreach ($c in $sender.Controls) { if ($c -is [Windows.Forms.TabControl]) { $tabs = $c; break } }
            if (!$tabs -or !$tabs.Bounds.Contains($e.Location)) { return }
            $index = Get-NKControlIndex $sender
            Set-NKActive $index
            if ($e.Button -eq 'Left') { Invoke-NKCommand AddTab $index }
            elseif ($e.Button -eq 'Right') { Invoke-NKExtra NewTabMenu $index @() }
        } catch { Set-NKNotice $_.Exception.Message }
    })
    $list = $View.List
    $list.ContextMenuStrip = $script:NKListMenu
    $list.add_BeforeLabelEdit({
        param($sender,$e)
        if (!$script:NKRenameArmed) { $e.CancelEdit = $true; return }
        $script:NKLabelEditing = $true
    })
    $list.add_AfterLabelEdit({
        param($sender,$e)
        $script:NKLabelEditing = $false
        try {
            $index = Get-NKControlIndex $sender
            $row = $sender.Items[$e.Item].Tag
            $target = Rename-NKItem $row.FullPath $e.Label
            if (!$target) { $e.CancelEdit = $true; return }
            Navigate-NK $index (Get-NKCurrentTab $index).Path Refresh $target
        } catch {
            $e.CancelEdit = $true
            [void][Windows.Forms.MessageBox]::Show($script:NKForm, $_.Exception.Message, '네칸 · 이름 바꾸기', 'OK', 'Warning')
        }
    })

    $list.add_MouseDoubleClick({
        param($sender,$e)
        try {
            if ($e.Button -eq 'Left' -and $sender.GetItemAt($e.X,$e.Y)) {
                Invoke-NKCommand Open (Get-NKControlIndex $sender) $sender.GetItemAt($e.X,$e.Y).Tag
            }
        } catch { Set-NKNotice $_.Exception.Message }
    })
    $list.add_MouseDown({
        param($sender,$e)
        try {
            $index = Get-NKControlIndex $sender
            Set-NKActive $index
            if ($e.Button -eq 'XButton1') { Invoke-NKCommand Back $index; return }
            if ($e.Button -eq 'XButton2') { Invoke-NKCommand Forward $index; return }
            $item = $sender.GetItemAt($e.X,$e.Y)
            if ($item -and $e.Button -eq 'Middle') {
                $sender.SelectedItems.Clear()
                $item.Selected = $true
                Invoke-NKCommand OpenTab $index
            }
        } catch { Set-NKNotice $_.Exception.Message }
    })
    $list.AllowDrop = $true
    $list.add_ItemDrag({
        try {
            $index = Get-NKControlIndex $this
            if ($script:NKPending.ContainsKey($index) -or $script:NKResults.ContainsKey($index)) { return }
            $files = [Collections.Specialized.StringCollection]::new()
            foreach ($item in $this.SelectedItems) { [void]$files.Add($item.Tag.FullPath) }
            if (!$files.Count) { return }
            $data = [Windows.Forms.DataObject]::new()
            $data.SetFileDropList($files)
            [void]$this.DoDragDrop($data, [Windows.Forms.DragDropEffects]'Copy,Move')
            Request-NKRefresh
        } catch { Set-NKNotice $_.Exception.Message }
    })
    $over = {
        param($sender,$e)
        $e.Effect = 'None'
        try {
            $index = Get-NKControlIndex $sender
            if ($script:NKPending.ContainsKey($index) -or $script:NKResults.ContainsKey($index)) { return }
            if ($e.Data.GetDataPresent('FileDrop')) {
                $effect = if ($e.KeyState -band 4) { 2 } else { 1 }
                $e.Effect = [int]$e.AllowedEffect -band $effect
            }
        } catch { Set-NKNotice $_.Exception.Message }
    }
    $list.add_DragEnter($over)
    $list.add_DragOver($over)
    $list.add_DragDrop({
        param($sender,$e)
        try {
            $index = Get-NKControlIndex $sender
            if ($script:NKPending.ContainsKey($index) -or $script:NKResults.ContainsKey($index)) { return }
            if ($e.Effect -notin 'Move','Copy') { return }
            $op = if ($e.Effect -eq 'Move') { 'MoveTo' } else { 'CopyTo' }
            $files = $e.Data.GetData('FileDrop')
            $e.Effect = 'None'
            Set-NKActive $index
            Invoke-NKAction $op $files (Get-NKCurrentTab $index).Path
        } catch { Set-NKNotice $_.Exception.Message }
    })
}

function Invoke-NKTick {
    foreach ($job in @(Receive-NKJobs)) {
        try {
            if ($job.Key -eq 'quick') { Complete-NKQuickJob $job }
            elseif ($job.Key -like 'tree*') { Complete-NKTreeJob $job }
            else { Complete-NKNavigation $job }
        } catch { Set-NKNotice $_.Exception.Message }
    }
    $now = [datetime]::UtcNow
    # 이름을 고치는 동안에는 목록을 다시 그리지 않는다(편집 상자가 닫히므로).
    if ($script:NKRefreshAt -le $now -and !$script:NKLabelEditing) {
        $script:NKRefreshAt = [datetime]::MaxValue
        foreach ($i in (Get-NKVisiblePanes)) {
            if (!$script:NKPending.ContainsKey($i) -and !$script:NKResults.ContainsKey($i)) {
                Navigate-NK $i (Get-NKCurrentTab $i).Path Refresh
            }
        }
    }
    if ($script:NKSaveAt -le $now) {
        $script:NKSaveAt = [datetime]::MaxValue
        try { Write-NKSession $script:NKFile $script:NKSession }
        catch { Set-NKNotice "세션 저장 실패 · $($_.Exception.Message)" }
    }
    try { Receive-NKLinkRequest } catch { }
}

function Start-NeKan {
    $ErrorActionPreference = 'Stop'
    $sid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
    $created = $false
    $lock = [Threading.Mutex]::new($false,"Local\NeKan-$sid",[ref]$created)
    $timer = [Windows.Forms.Timer]::new()
    $script:NKForm = $null
    $script:NKListMenu = $null
    try {
        if (!$created) {
            [void][Windows.Forms.MessageBox]::Show('네칸이 이미 실행 중입니다.','네칸')
            return
        }
        $script:NKFile = [IO.Path]::Combine([Environment]::GetFolderPath('LocalApplicationData'),'NeKan','session.json')
        $script:NKSession = Read-NKSession $script:NKFile ([Environment]::GetFolderPath('UserProfile'))
        $script:NKResultCache.Clear()
        $script:NKClosedPath = @{}
        $script:NKPending = @{}
        $script:NKResults = @{}
        $script:NKSaveAt = $script:NKRefreshAt = [datetime]::MaxValue
        $script:NKRendering = $false
        Initialize-NKJobs
        New-NKView
        try {
            $iconPath = Save-TBIconFile 'NeKan' ([IO.Path]::Combine([Environment]::GetFolderPath('LocalApplicationData'),'NeKan','NeKan.ico'))
            $script:NKIconPath = $iconPath
            $relaunch = $null
            if ($script:NKScriptPath) {
                $line = [Environment]::CommandLine
                if ($line.IndexOf($script:NKScriptPath, [StringComparison]::OrdinalIgnoreCase) -ge 0) { $relaunch = $line }
                else {
                    $exe = [Diagnostics.Process]::GetCurrentProcess().MainModule.FileName
                    $relaunch = '"{0}" -NoProfile -STA -File "{1}"' -f $exe, $script:NKScriptPath
                }
            }
            [void](Enable-TBTaskbar $script:NKForm 'NeKan' 'NeKan' '네칸 NeKan' $iconPath $relaunch)
        } catch { }
        $script:NKListMenu = New-NKListMenu
        foreach ($v in $script:NKViews) { Connect-NKPane $v }
        foreach ($button in $script:NKTools.Controls) {
            $button.add_Click({ try { Invoke-NKCommand $this.Tag } catch { Set-NKNotice $_.Exception.Message } })
        }
        foreach ($n in 0..3) {
            $button = $script:NKLayoutButtons[$n]
            $button.Tag = $n+1
            $button.add_Click({ try { Switch-NKLayout $script:NKSession.Variants[[int]$this.Tag] } catch { Set-NKNotice $_.Exception.Message } })
            $button.add_MouseUp({ param($sender,$e) if ($e.Button -eq 'Right') { Show-NKLayoutMenu ([int]$sender.Tag) $sender } })
        }
        $script:NKLayoutMore.add_Click({ Show-NKLayoutMenu 0 $this })
        $script:NKQuery.add_TextChanged({
            $script:NKEditSerial++
            $script:NKQueryEdited = $script:NKEditSerial
            $script:NKQueryTabId = (Get-NKCurrentTab $script:NKSession.Active).Id
        })
        $script:NKQuery.add_Leave({ $script:NKFocusSerial++ })
        $script:NKFullFind.add_Click({ try { Invoke-NKCommand Full } catch { Set-NKNotice $_.Exception.Message } })
        $script:NKWinFind.add_Click({ try { Invoke-NKCommand Windows } catch { Set-NKNotice $_.Exception.Message } })
        $script:NKLocalFind.add_Click({ try { Invoke-NKCommand LocalFind } catch { Set-NKNotice $_.Exception.Message } })
        $script:NKFind.add_Click({ try { Invoke-NKCommand Find } catch { Set-NKNotice $_.Exception.Message } })
        $script:NKForm.KeyPreview = $true
        $script:NKForm.add_KeyDown({
            param($sender,$e)
            try { Invoke-NKKey $e } catch { Set-NKNotice $_.Exception.Message }
        })
        $timer.Interval = 100
        $timer.add_Tick({ try { Invoke-NKTick } catch { Set-NKNotice $_.Exception.Message } })
        $script:NKForm.add_Shown({
            $script:NKRendering = $false
            try {
                Set-NKSplitSizes
                Start-NKQuickLoad
                [void]$script:NKViews[$script:NKSession.Active].List.Focus()
                foreach ($i in (Get-NKVisiblePanes)) {
                    Navigate-NK $i (Get-NKCurrentTab $i).Path
                }
                if (!$script:NKSession.HelpSeen) {
                    $script:NKSession.HelpSeen = $true
                    Set-NKDirty
                    [void]$script:NKForm.BeginInvoke([Action]{ try { Show-NKQuickHelp } catch { Set-NKNotice $_.Exception.Message } })
                }
                if ($script:NKSession.FindAllAtStart) { Start-NKFindAllBackground }
                if ($script:NKStateWarning) { Set-NKNotice $script:NKStateWarning }
            } catch { Set-NKNotice $_.Exception.Message }
        })
        $script:NKForm.add_FormClosing({
            try { Write-NKSession $script:NKFile $script:NKSession }
            catch {
                [void][Windows.Forms.MessageBox]::Show($this,$_.Exception.Message,'세션 저장 실패','OK','Warning')
            }
        })
        $script:NKRendering = $true
        $script:NKForm.ActiveControl = $script:NKViews[$script:NKSession.Active].List
        $timer.Start()
        [void]$script:NKForm.ShowDialog()
    } finally {
        $timer.Dispose()
        $script:NKResultCache.Clear()
        if ($script:NKHelpForm -and !$script:NKHelpForm.IsDisposed) { $script:NKHelpForm.Dispose() }
        if ($script:NKForm) { $script:NKForm.Dispose() }
        if ($created) {
            foreach ($v in $script:NKViews) {
                if ($v.FilterTimer) { $v.FilterTimer.Dispose() }
                if ($v.Root -and !$v.Root.IsDisposed) { $v.Root.Dispose() }
            }
            if ($script:NKTips) { $script:NKTips.Dispose() }
            if ($script:NKGlyphFont) { $script:NKGlyphFont.Dispose() }
            if ($script:NKIcons) { $script:NKIcons.Dispose() }
            if ($script:NKLayoutImages) { $script:NKLayoutImages.Dispose() }
        }
        if ($script:NKSharedTree) { $script:NKSharedTree.Menu.Dispose() }
        foreach ($v in $script:NKViews) { if ($v.TreeInfo) { $v.TreeInfo.Menu.Dispose() } }
        if ($script:NKListMenu) { $script:NKListMenu.Dispose() }
        if ($script:NKGlyphFont) { $script:NKGlyphFont.Dispose() }
        $lock.Dispose()
        if ($created) { Close-NKJobs }
    }
}


try {
    if (!$SelfTest) {
        Start-NeKan
    } else {
        $parseErrors = $null
        $tokens = $null
        [void][System.Management.Automation.Language.Parser]::ParseFile(
            $PSCommandPath, [ref]$tokens, [ref]$parseErrors)
        foreach ($issue in $parseErrors) {
            throw "$($issue.Extent.StartLineNumber)행 $($issue.Extent.StartColumnNumber)열 · $($issue.Message)"
        }
        $session = New-NKSession 'C:\NeKan-Test'
        $script:NKTreeNoLoad = $true
        $script:NKPending = @{}
        $script:NKResults = @{}
        $doc = [pscustomobject]@{
            Name = '점검 [1].txt'
            FullPath = [IO.Path]::Combine($session.Panes[0].Tabs[0].Path, '점검 [1].txt')
            IsDir = $false
            Size = 1024L
            Modified = [datetime]::Now
            Created = [datetime]::Now.AddDays(-1)
            ParentPath = $session.Panes[0].Tabs[0].Path
        }
        $folderDoc = [pscustomobject]@{
            Name = '점검 폴더'
            FullPath = [IO.Path]::Combine($session.Panes[0].Tabs[0].Path, '점검 폴더')
            IsDir = $true
            Size = -1L
            Modified = [datetime]::Now
            Created = [datetime]::Now.AddDays(-1)
            ParentPath = $session.Panes[0].Tabs[0].Path
        }
        $script:NKSession = $session
        $script:NKRendering = $true
        try {
            New-NKView
            if ($script:NKViews.Count -ne 4) { throw '패널 생성 오류' }
            foreach ($control in @($script:NKQuery,$script:NKFind,$script:NKLocalFind,$script:NKFullFind,$script:NKWinFind)) {
                if (!$control -or !$control.Parent) { throw '검색 컨트롤 생성 오류' }
            }
            foreach ($mode in 'Local','Search') {
                Set-NKSearchMode $mode
                if ($script:NKSearchMode -ne $mode) { throw '검색 모드 전환 오류' }
            }
            if ($script:NKLayouts.Count -ne 16) { throw '칸 배치 목록 오류' }
            foreach ($l in $script:NKLayouts.Values) {
                Set-NKSessionLayout $session $l.Id
                Set-NKLayout
                $script:NKForm.PerformLayout()
                for ($i = 0; $i -lt 4; $i++) {
                    $root = $script:NKViews[$i].Root
                    if ($l.Panes -contains $i) { if (!$root.Parent -or $root.FindForm() -ne $script:NKForm) { throw "$($l.Name) 배치의 $($i+1)칸 구성 오류" } }
                    elseif ($root.Parent) { throw "$($l.Name) 배치의 숨김 칸 오류" }
                }
                if ($script:NKLayoutSplits.Count -ne $l.Count - 1) { throw "$($l.Name) 배치의 분할 수 오류" }
                if (!$script:NKLayoutImages.Images.ContainsKey($l.Id)) { throw "$($l.Name) 배치 아이콘 오류" }
            }
            $json = ConvertTo-NKSessionJson $session
            $back = ConvertFrom-NKSessionJson $json
            if ($back.Layout -ne $session.Layout -or $back.Count -ne $session.Count -or
                $back.Variants[3] -ne $session.Variants[3] -or $back.Variants[4] -ne $session.Variants[4]) { throw '칸 배치 저장 오류' }
            $legacyPanes = @(foreach ($i in 0..3) { @{ selected = 0; paths = @('C:\NeKan-Test') } })
            $legacy = ConvertFrom-NKSessionJson (ConvertTo-Json @{ count = 3; active = 0; panes = $legacyPanes } -Depth 6)
            if ($legacy.Layout -ne '3L') { throw '이전 세션 배치 오류' }
            $bad = ConvertFrom-NKSessionJson (ConvertTo-Json @{ count = 2; active = 0; layout = 'XX'; panes = $legacyPanes } -Depth 6)
            if ($bad.Layout -ne '2COL') { throw '잘못된 배치 복구 오류' }
            $mismatch = ConvertFrom-NKSessionJson (ConvertTo-Json @{ count = 3; active = 0; layout = '4G'; panes = $legacyPanes } -Depth 6)
            if ($mismatch.Layout -ne '3L') { throw '칸 수 불일치 복구 오류' }
            $session.Splits['3T'] = [double[]]@(0.3, 0.6)
            Set-NKSessionLayout $session '3T'; Set-NKLayout
            if ([Math]::Abs($script:NKLayoutSplits[0].Ratio - 0.3) -gt 0.0001 -or [Math]::Abs($script:NKLayoutSplits[1].Ratio - 0.6) -gt 0.0001) { throw '칸 크기 복원 오류' }
            $session.Splits['4G'] = [double[]]@(0.5, 0.5, 0.5)
            $back = ConvertFrom-NKSessionJson (ConvertTo-NKSessionJson $session)
            if ([Math]::Abs($back.Splits['3T'][1] - 0.6) -gt 0.0001 -or $back.Splits['4G'].Count -ne 3) { throw '칸 크기 저장 오류' }
            $badSplits = ConvertFrom-NKSessionJson (ConvertTo-Json @{ count = 3; active = 0; panes = $legacyPanes; splits = @{ '3T' = @(0.3); '4G' = @(0.99, 0.5, 0.5); 'XX' = @(0.5) } } -Depth 6)
            if ($badSplits.Splits.Count -ne 0) { throw '잘못된 칸 크기 복구 오류' }
            $twoSplits = ConvertFrom-NKSessionJson (ConvertTo-Json @{ count = 2; active = 0; panes = $legacyPanes; splits = @{ '2COL' = @(0.4) } } -Depth 6)
            if ([Math]::Abs($twoSplits.Splits['2COL'][0] - 0.4) -gt 0.0001) { throw '2칸 크기 저장 오류' }
            [void]$session.Splits.Remove('3T')
            Set-NKSessionLayout $session '3T'; Set-NKLayout
            if ([Math]::Abs($script:NKLayoutSplits[0].Ratio - 0.5) -gt 0.0001) { throw '칸 크기 초기화 오류' }
            $ico = Get-TBIconBytes 'NeKan'
            if ($ico.Length -lt 100 -or $ico[0] -ne 0 -or $ico[2] -ne 1 -or $ico[4] -ne 5) { throw '아이콘 파일 생성 오류' }
            $ico = Get-TBIconBytes 'FindAll'
            if ($ico.Length -lt 100 -or $ico[4] -ne 5) { throw 'FindAll 아이콘 생성 오류' }
            $bmp = New-TBIconBitmap 'NeKan' 48
            try { if ($bmp.Width -ne 48 -or $bmp.GetPixel(0,0).A -ne 0 -or $bmp.GetPixel(24,24).A -eq 0) { throw '아이콘 그림 오류' } } finally { $bmp.Dispose() }
            if (!(Test-TBOneShot 'powershell.exe -STA -File C:\a\NeKan.ps1')) { throw '실행 방식 판별 오류 1' }
            if (Test-TBOneShot 'powershell.exe -NoExit -STA -File C:\a\NeKan.ps1') { throw '실행 방식 판별 오류 2' }
            if (Test-TBOneShot '"C:\Windows\powershell.exe"') { throw '실행 방식 판별 오류 3' }
            if (!(Test-TBOneShot '"C:\Windows\powershell.exe" "-Command" "& ''C:\a\NeKan.ps1''"')) { throw '실행 방식 판별 오류 4' }
            $chain = Get-NKPathChain 'C:\a\b'
            if ($chain.Count -ne 3 -or $chain[0] -ne 'C:\' -or $chain[2] -ne 'C:\a\b') { throw '경로 단계 오류' }
            $chain = Get-NKPathChain '\\srv\share\x'
            if ($chain.Count -ne 2 -or $chain[0] -ne '\\srv\share') { throw '공유 경로 단계 오류' }
            $opt = ConvertFrom-NKSessionJson (ConvertTo-Json @{ count = 2; active = 0; panes = $legacyPanes } -Depth 6)
            if ($opt.NewTab -ne 'Current' -or $opt.Tree -ne 'Shared' -or $opt.TreeWidth -ne 220 -or $opt.PaneTreeWidth -ne 170) { throw '옵션 기본값 오류' }
            $opt = ConvertFrom-NKSessionJson (ConvertTo-Json @{ count = 2; active = 0; panes = $legacyPanes; newTab = 'Custom'; newTabPath = 'D:\work\'; tree = 'Pane'; treeWidth = 9999; paneTreeWidth = 10 } -Depth 6)
            if ($opt.NewTab -ne 'Custom' -or $opt.NewTabPath -ne 'D:\work' -or $opt.Tree -ne 'Pane' -or $opt.TreeWidth -ne 600 -or $opt.PaneTreeWidth -ne 80) { throw '옵션 읽기 오류' }
            $opt = ConvertFrom-NKSessionJson (ConvertTo-Json @{ count = 2; active = 0; panes = $legacyPanes; newTab = 'Custom'; tree = 'XX'; treeWidth = 'wide' } -Depth 6)
            if ($opt.NewTab -ne 'Current' -or $opt.Tree -ne 'Shared' -or $opt.TreeWidth -ne 220) { throw '잘못된 옵션 복구 오류' }
            $session.NewTab = 'Documents'; $session.Tree = 'Pane'; $session.PaneTreeWidth = 200
            $back = ConvertFrom-NKSessionJson (ConvertTo-NKSessionJson $session)
            if ($back.NewTab -ne 'Documents' -or $back.Tree -ne 'Pane' -or $back.PaneTreeWidth -ne 200) { throw '옵션 저장 오류' }
            $hs = ConvertFrom-NKSessionJson (ConvertTo-Json @{ count = 2; active = 0; panes = $legacyPanes } -Depth 6)
            if ($hs.HelpSeen) { throw '도움말 기본값 오류' }
            $hs.HelpSeen = $true
            $hb = ConvertFrom-NKSessionJson (ConvertTo-NKSessionJson $hs)
            if (!$hb.HelpSeen) { throw '도움말 저장 오류' }
            if ($hs.FindAllAtStart -ne $false) { throw 'FindAll 함께 열기 기본값 오류' }
            $hs.FindAllAtStart = $true
            if ((ConvertFrom-NKSessionJson (ConvertTo-NKSessionJson $hs)).FindAllAtStart -ne $true) { throw 'FindAll 함께 열기 저장 오류' }
            if ((ConvertFrom-NKSessionJson (ConvertTo-Json @{ count = 2; active = 0; panes = $legacyPanes; findAllAtStart = 'yes' } -Depth 6)).FindAllAtStart -ne $false) { throw 'FindAll 함께 열기 읽기 오류' }
            if ((Get-NKNewTabPath 0) -ne (ConvertTo-NKPath ([Environment]::GetFolderPath('MyDocuments')))) { throw '새 탭 위치 오류' }
            $session.NewTab = 'Current'
            if ((Get-NKNewTabPath 0) -ne $session.Panes[0].Tabs[0].Path) { throw '새 탭 현재 폴더 오류' }
            $session.Tree = 'Shared'
            $info = $script:NKSharedTree
            $node = Show-NKTreePath $info 'C:\NeKan-Test\하위'
            if ($info.Tree.SelectedNode -ne $node -or $node.Tag.Path -ne 'C:\NeKan-Test\하위') { throw '트리 경로 표시 오류' }
            Set-NKTreeChildren $info $node @('나중', '가나')
            if ($node.Nodes.Count -ne 2 -or $node.Nodes[0].Text -ne '가나' -or !$node.Tag.Loaded) { throw '트리 하위 폴더 오류' }
            $parent = $node.Parent
            Set-NKTreeChildren $info $parent @('기타')
            if ($parent.Nodes.Count -ne 2 -or $parent.Nodes.IndexOfKey('C:\NeKan-Test\하위') -lt 0) { throw '트리 현재 경로 유지 오류' }
            if ($node.Nodes.Count -ne 2) { throw '트리 하위 구조 유지 오류' }
            $deep = Show-NKTreePath $info 'C:\NeKan-Test\하위\가나'
            if ($deep.Parent -ne $node -or $info.Tree.SelectedNode -ne $deep) { throw '트리 하위 이동 오류' }
            $unc = Show-NKTreePath $info '\\srv\share\x'
            if ($unc.Parent.Text -ne '\\srv\share') { throw '트리 공유 경로 오류' }
            if ((@((Get-NKLayout '3T').Panes) -join ',') -ne '0,2,3') { throw '위 1 + 아래 2 칸 번호 오류' }
            if ((@((Get-NKLayout '3L').Panes) -join ',') -ne '0,1,3') { throw '왼쪽 1 + 오른쪽 2 칸 번호 오류' }
            if ((@((Get-NKLayout '2ROW').Panes) -join ',') -ne '0,2') { throw '위아래 2칸 칸 번호 오류' }
            if ((Get-NKPaneAtSamePlace '4G' '3T' 1) -ne 0 -or (Get-NKPaneAtSamePlace '4G' '3T' 3) -ne 3) { throw '같은 자리 칸 찾기 오류' }
            if ((Get-NKPaneAtSamePlace '4G' '3L' 2) -ne 0 -or (Get-NKPaneAtSamePlace '4G' '2ROW' 3) -ne 2) { throw '같은 자리 칸 찾기 오류 2' }
            $old = @(foreach ($i in 0..3) { @{ selected = 0; paths = @("C:\칸$i") } })
            $moved = ConvertFrom-NKSessionJson (ConvertTo-Json @{ count = 3; active = 2; layout = '3T'; panes = $old } -Depth 6)
            if ($moved.Panes[2].Tabs[0].Path -ne 'C:\칸1' -or $moved.Panes[3].Tabs[0].Path -ne 'C:\칸2' -or $moved.Panes[1].Tabs[0].Path -ne 'C:\칸3' -or $moved.Active -ne 3) { throw '이전 세션 칸 옮기기 오류' }
            $kept = ConvertFrom-NKSessionJson (ConvertTo-Json @{ count = 3; active = 3; layout = '3T'; panes = $old; paneOrder = 2 } -Depth 6)
            if ($kept.Panes[1].Tabs[0].Path -ne 'C:\칸1' -or $kept.Active -ne 3) { throw '새 세션 칸 유지 오류' }
            $hidden = ConvertFrom-NKSessionJson (ConvertTo-Json @{ count = 3; active = 1; layout = '3T'; panes = $old; paneOrder = 2 } -Depth 6)
            if ($hidden.Active -ne 0) { throw '숨은 활성 칸 보정 오류' }
            $script:NKQuickAccess = @([pscustomobject]@{ Name = '팀 공유'; Path = '\\srv\team' }, [pscustomobject]@{ Name = '문서함'; Path = 'C:\Work' })
            Update-NKTreeQuick $info
            $qi = $info.Tree.Nodes.IndexOfKey('<quick>')
            if ($qi -lt 0 -or $info.Tree.Nodes[$qi].Nodes.Count -ne 2) { throw 'Windows 바로 가기 트리 오류' }
            $di = -1
            for ($j = 0; $j -lt $info.Tree.Nodes.Count; $j++) { if ($info.Tree.Nodes[$j].ImageKey -eq 'k<drive>') { $di = $j; break } }
            if ($di -ge 0 -and $qi -gt $di) { throw 'Windows 바로 가기 위치 오류' }
            Update-NKTreeQuick $info
            $count = 0; foreach ($n in $info.Tree.Nodes) { if ($n.Name -eq '<quick>') { $count++ } }
            if ($count -ne 1) { throw 'Windows 바로 가기 중복 오류' }
            $script:NKQuickAccess = @()
            if ((New-NKFolderName 'C:\NeKan-Test-없는-폴더') -ne 'C:\NeKan-Test-없는-폴더\새 폴더') { throw '새 폴더 이름 오류' }
            if ($null -ne (Rename-NKItem 'C:\NeKan-Test\a.txt' 'a.txt')) { throw '같은 이름 바꾸기 오류' }
            if ($null -ne (Rename-NKItem 'C:\NeKan-Test\a.txt' '   ')) { throw '빈 이름 바꾸기 오류' }
            foreach ($tb in $script:NKViews[0].PaneTools) { if (!$tb.Tag) { throw '칸 버튼 오류' } }
            if ($script:NKViews[0].PaneTools.Count -ne 5) { throw '칸 버튼 수 오류' }
            $cols = ConvertFrom-NKSessionJson (ConvertTo-Json @{ count = 2; active = 0; panes = $legacyPanes; columns = @{ hidden = @('Size', 'Name', 'XX', 'Size'); widths = @{ Type = 5000; Created = 'x'; Bad = 100; Modified = 140 } } } -Depth 6)
            if (($cols.ColumnHidden -join ',') -ne 'Size' -or $cols.ColumnWidths['Type'] -ne 1000 -or $cols.ColumnWidths.ContainsKey('Created') -or $cols.ColumnWidths.ContainsKey('Bad') -or $cols.ColumnWidths['Modified'] -ne 140) { throw '열 설정 읽기 오류' }
            $none = ConvertFrom-NKSessionJson (ConvertTo-Json @{ count = 2; active = 0; panes = $legacyPanes } -Depth 6)
            if ($none.ColumnHidden.Count -ne 0 -or $none.ColumnWidths.Count -ne 0) { throw '열 설정 기본값 오류' }
            $script:NKViews[0].SortColumn = 3
            Set-NKColumnVisible 'Modified' $false
            if ($script:NKViews[0].List.Columns[3].Width -ne 0 -or $script:NKViews[0].SortColumn -ne 0) { throw '열 숨기기 오류' }
            Set-NKColumnVisible 'Name' $false
            if ($script:NKViews[1].List.Columns[0].Width -eq 0) { throw '이름 열 숨김 방지 오류' }
            $session.ColumnWidths['Type'] = 150
            Update-NKColumns
            if ($script:NKViews[2].List.Columns[1].Width -ne 150) { throw '열 너비 적용 오류' }
            $back = ConvertFrom-NKSessionJson (ConvertTo-NKSessionJson $session)
            if (($back.ColumnHidden -join ',') -ne 'Modified' -or $back.ColumnWidths['Type'] -ne 150) { throw '열 설정 저장 오류' }
            Set-NKColumnVisible 'Modified' $true
            if ($script:NKViews[0].List.Columns[3].Width -ne 125) { throw '열 다시 표시 오류' }
            Reset-NKColumns
            if ($script:NKViews[0].List.Columns[1].Width -ne 120) { throw '열 기본값 복원 오류' }
            $session.Splits = @{}
            Set-NKSessionLayout $session '4G'
            Set-NKLayout
            for ($k = 0; $k -lt $script:NKColumns.Count; $k++) {
                $script:NKViews[0].SortColumn = $k
                Show-NKRows 0 @($doc,$folderDoc) '점검'
                if ($script:NKViews[0].List.Items.Count -ne 2) { throw '정렬 항목 오류' }
                if (!$script:NKViews[0].List.Items[0].Tag.IsDir) { throw '정렬 순서 오류' }
            }
            $script:NKViews[0].SortColumn = 0
            foreach ($i in 0..3) {
                Update-NKHeader $i
                $view = $script:NKViews[$i]
                Show-NKRows $i @($doc) '점검'
                if ($view.List.Items.Count -ne 1) { throw '항목 표시 오류' }
                if ($view.List.Columns.Count -ne $script:NKColumns.Count) { throw '열 구성 오류' }
                $shown = $view.List.Items[0]
                if (!$shown.ImageKey -or !$script:NKIcons.Images.ContainsKey($shown.ImageKey)) { throw '아이콘 표시 오류' }
                if (!$shown.SubItems[1].Text) { throw '형식 표시 오류' }
                if (!$shown.SubItems[4].Text) { throw '만든 날짜 표시 오류' }
                $view.Filter.Text = 'missing'
                Show-NKRows $i @($doc) '점검'
                if ($view.List.Items.Count) { throw '필터 적용 오류' }
                $view.Filter.Clear()
                Show-NKRows $i @() ''
                if ($view.List.Items.Count -ne 0) { throw '항목 초기화 오류' }
            }
            $hf = New-NKHelpForm
            try {
                $hbox = $hf.Controls.Find('HelpBox',$true)[0]
                if (!$hbox -or $hbox.Text.IndexOf('단축키') -lt 0 -or $hbox.Text.IndexOf('처음 1분') -lt 0) { throw '빠른 도움말 구성 오류' }
                if ($hbox.Text.IndexOf('|') -ge 0 -or $hbox.Text.IndexOf('# ') -ge 0) { throw '빠른 도움말 서식 오류' }
                if (!$hf.Controls.Find('HelpBox',$true)[0].Text.Contains('바탕 화면 바로 가기')) { throw '빠른 도움말 바로 가기 안내 오류' }
            } finally {
                $hf.Dispose()
                foreach ($fo in $hf.Tag.Values) { $fo.Dispose() }
            }
            $helpDir = [IO.Path]::Combine([IO.Path]::GetTempPath(), 'NeKan-selftest-' + [Guid]::NewGuid().ToString('N'))
            try {
                $index = Export-NKHelp $helpDir
                if (![IO.File]::Exists($index)) { throw '자세한 도움말 내보내기 오류' }
                $count = @([IO.Directory]::GetFiles($helpDir)).Count
                if ($count -ne $script:NKHelpFiles.Count -or $count -lt 13) { throw '자세한 도움말 파일 수 오류' }
                foreach ($name in $script:NKHelpFiles.Keys) {
                    if ($name -like '*.html' -and $script:NKHelpFiles[$name].IndexOf('</html>') -lt 0) { throw "자세한 도움말 내용 오류 ($name)" }
                }
            } finally { if ([IO.Directory]::Exists($helpDir)) { [IO.Directory]::Delete($helpDir, $true) } }
            $ffText = Get-NKFindAllText
            $tk = $null; $er = $null
            [void][Management.Automation.Language.Parser]::ParseInput($ffText,[ref]$tk,[ref]$er)
            if ($er.Count) { throw "FindAll 원본 구문 오류 ($($er.Count)개)" }
            if ($ffText.IndexOf('function ffgui') -lt 0 -or $ffText.IndexOf('FindAll vF9.4') -lt 0) { throw 'FindAll 원본 내용 오류' }
            if (!@($ffText -split "`r`n" | Where-Object { $_.StartsWith("'@") }).Count) { throw 'FindAll 원본 복원 오류' }
            $ffDir = [IO.Path]::Combine([IO.Path]::GetTempPath(), 'NeKan-SelfTest-' + [guid]::NewGuid())
            try {
                $ffPath = Export-NKFindAll $ffDir
                if ([IO.File]::ReadAllText($ffPath) -cne $ffText) { throw 'FindAll 꺼내기 내용 오류' }
                $ffTime = [IO.File]::GetLastWriteTimeUtc($ffPath)
                Start-Sleep -Milliseconds 50
                [void](Export-NKFindAll $ffDir)
                if ([IO.File]::GetLastWriteTimeUtc($ffPath) -ne $ffTime) { throw 'FindAll 꺼내기 중복 쓰기 오류' }
                $script:NKLinkDirOverride = [IO.Path]::Combine($ffDir,'link')
                Write-NKLinkFile 'x.json' @{ path = 'C:\a b\c.txt'; isDir = $false }
                $lr = Read-NKLinkFile 'x.json'
                if (!$lr -or $lr.path -ne 'C:\a b\c.txt' -or $lr.isDir -ne $false) { throw '연동 파일 읽기 오류' }
                if ([IO.File]::Exists([IO.Path]::Combine($script:NKLinkDirOverride,'x.json'))) { throw '연동 파일 삭제 오류' }
                if ($null -ne (Read-NKLinkFile 'x.json')) { throw '연동 파일 중복 읽기 오류' }
                $old = @{ path = 'C:\x'; isDir = $true; time = [datetime]::UtcNow.AddMinutes(-2).ToString('o') } | ConvertTo-Json -Compress
                [IO.File]::WriteAllText([IO.Path]::Combine($script:NKLinkDirOverride,'x.json'),$old)
                if ($null -ne (Read-NKLinkFile 'x.json')) { throw '오래된 연동 파일 무시 오류' }
                $fa = New-NKFindAllArguments "C:\it's\FindAll.ps1"
                $fm = New-NKFindAllArguments 'C:\a\FindAll.ps1' -Minimized
                if ($fm.IndexOf('$global:NKFFStartMin = $true') -lt 0 -or (New-NKFindAllArguments 'C:\a\FindAll.ps1').IndexOf('NKFFStartMin') -ge 0) { throw 'FindAll 최소화 인자 오류' }
                if ($fa.IndexOf("'C:\it''s\FindAll.ps1'") -lt 0 -or ($fa.ToCharArray() | Where-Object { $_ -eq '"' }).Count -ne 2) { throw 'FindAll 실행 인자 오류' }
            } finally {
                $script:NKLinkDirOverride = $null
                if ([IO.Directory]::Exists($ffDir)) { [IO.Directory]::Delete($ffDir, $true) }
            }
        } finally {
            if ($script:NKSharedTree) { $script:NKSharedTree.Menu.Dispose() }
            foreach ($v in $script:NKViews) { if ($v.TreeInfo) { $v.TreeInfo.Menu.Dispose() } }
            foreach ($v in $script:NKViews) { if ($v.FilterTimer) { $v.FilterTimer.Dispose() } }
            if ($script:NKTips) { $script:NKTips.Dispose() }
            if ($script:NKForm) { $script:NKForm.Dispose() }
            foreach ($v in $script:NKViews) { if ($v.Root -and !$v.Root.IsDisposed) { $v.Root.Dispose() } }
            if ($script:NKIcons) { $script:NKIcons.Dispose() }
            if ($script:NKLayoutImages) { $script:NKLayoutImages.Dispose() }
        }
        $taskbar = if (Initialize-TBShell) { '전용 묶음' } else { '창 아이콘만 — ISE 실행 또는 Add-Type 제한' }
        '네칸 자체 점검에 성공했습니다. (아이콘: {0} · 작업 표시줄: {1})' -f $(if ($script:NKShellInfo) { 'Windows 기본 아이콘' } else { '내장 기본 아이콘 — Add-Type 제한' }), $taskbar
    }
} catch {
    $err = $_
    $location = $err.InvocationInfo
    $message = "네칸 실행 오류 ($($location.ScriptLineNumber)행 $($location.OffsetInLine)열) · $($err.Exception.Message)"
    if (!$SelfTest) {
        try {
            [void][Windows.Forms.MessageBox]::Show("네칸을 시작하지 못했습니다.`n`n$message`n`n이 창을 사진으로 찍어 파일을 보내 준 분께 전달해 주세요.", '네칸 실행 오류', 'OK', 'Error')
        } catch { }
    }
    throw "$message
$($err.ScriptStackTrace)"
}
