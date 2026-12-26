"""Tell the teacher when the installed plugin is older than the one on GitHub main.

Reads only the public plugin.json; sends nothing about the teacher or the board. Never stops a board
from being built. A Claude app zip carries no plugin.json, so nothing is checked there.
Set CHILSEO_SKIP_VERSION_CHECK=1 to turn it off (the tests do).
"""
import json, os, re, urllib.request
from pathlib import Path

URL = ('https://raw.githubusercontent.com/sunrisebell8027-glitch/chilseo-claude-plugins/'
       'main/plugins/chilseo-docs/.claude-plugin/plugin.json')
PLUGIN = Path(__file__).resolve().parents[3]
TIMEOUT = 3


def number(version):
    if not isinstance(version, str) or not re.fullmatch(r'\d+(\.\d+)*', version):
        raise ValueError(version)
    return tuple(int(n) for n in version.split('.'))


def installed(plugin=PLUGIN):
    """이 플러그인의 판. plugin.json이 없으면(Claude 앱 zip) None."""
    try:
        data = json.loads((plugin / '.claude-plugin' / 'plugin.json').read_text(encoding='utf-8'))
        return data['version'] if data.get('name') == 'chilseo-docs' else None
    except (OSError, ValueError, KeyError, AttributeError):
        return None


def latest():
    with urllib.request.urlopen(URL, timeout=TIMEOUT) as r:
        return json.loads(r.read().decode('utf-8'))['version']


def how_to_update(plugin=PLUGIN):
    # 저장소를 내려받아 그대로 쓰는 폴더는 plugins/chilseo-docs의 두 칸 위에 .git이 있다
    if (plugin.parents[1] / '.git').exists():
        return f'{plugin.parents[1]} 폴더를 최신 main으로 맞춰 주세요.'
    return ('터미널에서 claude plugin marketplace update chilseo-plugins, '
            'claude plugin update chilseo-docs@chilseo-plugins를 차례로 실행하고 Claude Code를 다시 시작해 주세요.')


def notice(plugin=PLUGIN, fetch=latest):
    """알릴 말 한 줄. 최신판이거나 확인할 것이 없으면 None."""
    if os.environ.get('CHILSEO_SKIP_VERSION_CHECK') == '1': return None
    mine = installed(plugin)
    if mine is None: return None
    try:
        new = fetch()
        old = number(mine) < number(new)
    except Exception:  # 인터넷이 없거나 응답이 이상해도 보드는 만든다
        return f'[플러그인] 최신판인지 확인하지 못했어요. 지금 쓰는 판은 {mine}이에요.'
    if not old: return None
    return f'[플러그인] 옛 판이에요. 지금 {mine}, 최신 {new}. 새 기능이 보드에서 빠질 수 있어요. {how_to_update(plugin)}'
