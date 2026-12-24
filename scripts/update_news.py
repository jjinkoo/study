"""학교 소식·교육청 소식·학사일정을 모아 data/news.json 에 저장합니다."""
import html
import json
import re
import sys
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "data" / "news.json"
SCHOOL = "https://yeoyang.jge.ms.kr/yeoyang_ms/na/ntt/"
BOARDS = [("공지", "152231"), ("가정통신문", "152236"), ("학교행사", "152237")]
EDU_RSS = "https://www.jngjedu.kr/rss/S1N1.xml"
KST = timezone(timedelta(hours=9))


def get(url, **params):
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def clean(text):
    text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    text = re.sub(r"\s+", " ", text).strip()
    m = re.fullmatch(r"가정통신문 제\d+호\s*\((.+)\)", text)
    return m.group(1) if m else text


def parse_board(page):
    """일반 게시판(data-id)과 사진 게시판(data-param)을 모두 읽습니다."""
    pat = (r'data-(?:id|param)="(\d+)"[^>]*class="[^"]*(?:nttInfoBtn|selectNttInfo)[^"]*"[^>]*>'
           r"(.*?)(\d{4})\.(\d{2})\.(\d{2})")
    for sn, body, y, m, d in re.findall(pat, page, re.S):
        photo = re.search(r'class="lst_tit"[^>]*>(.*?)</span>', body, re.S)
        yield sn, clean(photo.group(1) if photo else body.split("</a>")[0]), f"{y}-{m}-{d}"


def school():
    items = []
    for tag, mi in BOARDS:
        rows = list(parse_board(get(SCHOOL + "selectNttList.do", mi=mi, bbsId=mi)))
        if not rows:
            raise ValueError(f"{tag} 게시판에서 글을 찾지 못했습니다")
        for sn, title, day in rows[:6]:
            items.append({"tag": tag, "title": title, "date": day,
                          "url": f"{SCHOOL}selectNttInfo.do?mi={mi}&nttSn={sn}&bbsId={mi}"})
    return sorted(items, key=lambda x: x["date"], reverse=True)[:6]


def edu():
    items = []
    for body in re.findall(r"<item>(.*?)</item>", get(EDU_RSS), re.S)[:6]:
        f = {k: re.search(rf"<{k}>(.*?)</{k}>", body, re.S).group(1) for k in ("title", "link", "pubDate")}
        title = clean(f["title"].replace("<![CDATA[", "").replace("]]>", ""))
        items.append({"title": title, "date": f["pubDate"].strip()[:10], "url": html.unescape(f["link"].strip())})
    return items


def merge_days(days):
    """이어지는 같은 행사(주말 포함)를 한 기간으로 묶습니다."""
    out = []
    for day, name in sorted(set(days)):
        prev = next((e for e in reversed(out) if e["title"] == name), None)
        if prev and (date.fromisoformat(day) - date.fromisoformat(prev["end"])).days <= 3:
            prev["end"] = day
        else:
            out.append({"title": name, "start": day, "end": day})
    return out


def schedule():
    today = datetime.now(KST).date()
    days = []
    # shortcut: 인증키가 없으면 한 번에 5건만 옵니다. 하루 3건이 넘는 날이 생기면 나이스 인증키를 발급받아 쓰세요.
    for n in range(-39, 90, 2):
        a = today + timedelta(n)
        r = json.loads(get("https://open.neis.go.kr/hub/SchoolSchedule", Type="json",
                           ATPT_OFCDC_SC_CODE="Q10", SD_SCHUL_CODE="8512023",
                           AA_FROM_YMD=f"{a:%Y%m%d}", AA_TO_YMD=f"{a + timedelta(1):%Y%m%d}"))
        if "SchoolSchedule" not in r:
            if r["RESULT"]["CODE"] == "INFO-200":  # 해당 기간에 일정 없음
                continue
            raise ValueError(r["RESULT"])
        for x in r["SchoolSchedule"][1]["row"]:
            if x["EVENT_NM"] != "토요휴업일":
                d = x["AA_YMD"]
                days.append((f"{d[:4]}-{d[4:6]}-{d[6:]}", x["EVENT_NM"].strip()))
    return [e for e in merge_days(days) if e["end"] >= today.isoformat()]


def self_test():
    assert clean("가정통신문 제55호(진로 &amp; 체험 안내)") == "진로 & 체험 안내"
    assert merge_days([("2027-01-08", "방학"), ("2027-01-11", "방학"), ("2027-02-05", "방학")]) == [
        {"title": "방학", "start": "2027-01-08", "end": "2027-01-11"},
        {"title": "방학", "start": "2027-02-05", "end": "2027-02-05"}]
    row = '<a href="javascript:" data-id="7" class="nttInfoBtn"> 시험 안내</a><td>2026.12.01</td>'
    assert list(parse_board(row)) == [("7", "시험 안내", "2026-12-01")]


def main():
    self_test()
    data = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    ok = 0
    for key, fn in (("school", school), ("edu", edu), ("schedule", schedule)):
        try:
            items = fn()
            if not items and key != "schedule":
                raise ValueError("결과가 비어 있습니다")
            data[key] = {"updated": datetime.now(KST).isoformat(timespec="minutes"), "items": items}
            ok += 1
        except Exception as e:  # 한 곳이 실패해도 이전 내용을 남기고 나머지는 갱신합니다
            print(f"::warning::{key} 갱신 실패: {e}")
    if not ok:
        sys.exit("모든 출처에서 갱신에 실패했습니다")
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
