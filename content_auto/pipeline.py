from __future__ import annotations

import csv
import html
import json
import logging
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from textwrap import dedent

ROOT = Path(__file__).resolve().parents[1]
TOPICS_CSV = ROOT / "topics" / "topics.csv"
OUTPUT_DIR = ROOT / "output"
LOG_FILE = OUTPUT_DIR / "pipeline.log"

SYSTEM_STRUCTURE = """
콘텐츠 자동 제작 시스템 구조
1. topics/topics.csv: topic, keywords, status 컬럼을 가진 작업 큐입니다. status=pending인 행만 처리합니다.
2. content_auto/pipeline.py: 조사 계획, 원고, SNS 문구, 이미지, 영상, review.html을 생성하는 실행 파일입니다.
3. output/<주제명>/: 주제별 결과물 저장 폴더입니다.
   - research_plan.md: 자료 조사 계획과 출처 목록
   - blog.md: 네이버 블로그 2,000자 내외 원고
   - titles.txt: 블로그 제목 후보 5개
   - instagram_cards.json: 카드뉴스 6장 문구
   - instagram_caption.md: 캡션과 해시태그 15개
   - threads.md: Threads 3가지 버전
   - reels.md: 30초 릴스 대본과 장면표
   - image_prompts.json: 플랫폼별 이미지 생성 프롬프트
   - images/: 한글 제목이 합성된 PNG 또는 SVG 이미지
   - reels_vertical.mp4: ffmpeg가 있으면 생성되는 세로형 영상
   - review.html: 검수용 단일 HTML
4. output/pipeline.log: 실패 단계 로그입니다. 한 단계가 실패해도 다음 결과물 생성을 계속합니다.

필요/API 키 목록
- OPENAI_API_KEY: 고품질 원고·요약·이미지 프롬프트 또는 이미지 생성 API 연동 시 사용합니다. 현재 프로그램은 키 없이도 템플릿 기반으로 실행됩니다.
- NAVER_CLIENT_ID, NAVER_CLIENT_SECRET: 네이버 검색 API로 출처 후보를 실시간 수집하도록 확장할 때 사용합니다.
- SERPAPI_API_KEY: 구글/네이버 검색 결과 수집 대체 수단으로 확장할 때 사용합니다.
- STABILITY_API_KEY: 외부 이미지 생성 서비스를 붙일 때 사용합니다.
- RUNWAY_API_KEY: 외부 영상 생성 서비스를 붙일 때 사용합니다.
""".strip()

@dataclass
class Topic:
    topic: str
    keywords: list[str]
    status: str


def slugify(name: str) -> str:
    return re.sub(r"[\\/:*?\"<>|\s]+", "_", name).strip("_") or "topic"


def setup_logging() -> None:
    OUTPUT_DIR.mkdir(exist_ok=True)
    logging.basicConfig(filename=LOG_FILE, level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", force=True)


def read_topics(path: Path = TOPICS_CSV) -> list[Topic]:
    with path.open(newline="", encoding="utf-8") as f:
        rows = csv.DictReader(f)
        return [Topic(r.get("topic", "").strip(), [k.strip() for k in r.get("keywords", "").split(",") if k.strip()], r.get("status", "").strip()) for r in rows if r.get("status", "").strip().lower() == "pending" and r.get("topic", "").strip()]


def safe_step(name: str, func, *args):
    try:
        return func(*args)
    except Exception as exc:  # keep pipeline moving by requirement
        logging.exception("FAILED step=%s error=%s", name, exc)
        return None


def sources(topic: str) -> list[str]:
    return [
        "국립중앙박물관 e뮤지엄: 유물 기본 정보와 시대·재질 확인",
        "국가유산청 국가유산포털: 역사적 맥락과 용어 검증",
        "한국민족문화대백과사전: 개념 정의와 시대 배경 확인",
        "국립문화유산연구원 자료: 제작 기법과 보존 관점 확인",
        f"주제어 '{topic}' 관련 전시 도록·학술 논문: 세부 사례 보강",
    ]


def write_research(out: Path, t: Topic) -> None:
    text = [f"# {t.topic} 자료 조사 계획", "", "## 조사 질문", f"- {t.topic}는 언제, 누구에게, 어떤 의미로 쓰였는가?", "- 오늘의 독자가 흥미를 느낄 반전 포인트는 무엇인가?", "- 사진·영상으로 보여줄 수 있는 형태, 문양, 사용 장면은 무엇인가?", "", "## 확인할 출처 목록"]
    text += [f"- {s}" for s in sources(t.topic)]
    (out / "research_plan.md").write_text("\n".join(text) + "\n", encoding="utf-8")


def blog_text(t: Topic) -> str:
    keys = t.keywords or [t.topic]
    main = keys[0]
    subs = [
        "그 물건, 사실은 권력의 언어였다",
        "예쁘다고만 보면 놓치는 결정적 단서",
        "오늘 집 안에 들어온 조선의 감각",
        "왜 지금 다시 봐야 할까",
    ]
    bodies = [
        "단순한 옛 물건으로 보면 이야기의 절반을 잃습니다. 생활의 도구였고, 취향의 선언이었으며, 때로는 시대가 원하는 품격을 보여 주는 상징이었습니다. 왕실과 사대부, 장인과 사용자의 선택이 한 표면에 겹쳐졌기 때문입니다. 흰빛이 깨끗하다는 감상에서 멈추지 말고, 그 흰빛을 만들기 위해 어떤 흙을 고르고 어떤 불을 견뎠는지 상상해 보세요.",
        "전통 물건의 힘은 디테일에 숨어 있습니다. 굽의 높이, 몸체의 곡선, 표면에 남은 미세한 흔적은 제작 방식과 사용 환경을 알려 줍니다. 그래서 박물관에서 이 물건을 볼 때는 사진 한 장을 찍고 끝내기보다, 10초만 더 머물러 선과 비례를 읽어야 합니다. 그 순간 전시품은 장식이 아니라 기록이 됩니다.",
        "요즘 전통 물건이 다시 주목받는 이유도 여기에 있습니다. 과거의 물건이지만 오늘의 공간에 놓아도 어색하지 않은 절제미가 있고, 과장하지 않으면서도 오래 보는 힘이 있습니다. 카드뉴스나 릴스에서는 이 지점을 전면에 내세우면 좋습니다. '예쁘다'보다 '왜 이렇게 만들었을까'라는 질문이 독자를 붙잡습니다.",
        "콘텐츠로 만들 때는 역사 정보와 감각적 장면을 함께 배치하세요. 먼저 강한 질문으로 시작하고, 다음에 시대 배경을 짧게 넣은 뒤, 마지막에는 관찰 포인트를 제안합니다. 그러면 독자는 지식을 소비하는 데서 끝나지 않고 다음 전시나 여행에서 직접 확인하고 싶어집니다.",
    ]
    paras = [f"# {main}, 조용한 물건이 남긴 뜨거운 역사\n"]
    for sub, body in zip(subs, bodies):
        paras.append(f"## {sub}\n")
        paras.append(
            f"{main}이라는 이름을 단순한 유물 라벨로 넘기면 안 됩니다. {body} "
            f"이때 {', '.join(keys)} 같은 핵심 키워드를 함께 기억하면 형태와 재료, 쓰임새 뒤에 숨은 한국사의 장면이 더 선명해집니다. "
            f"사람들은 {main}을 통해 무엇을 아꼈고 무엇을 과시했을까요? 이 질문 하나만 붙잡아도 진열장 안의 물건은 갑자기 살아 움직입니다.\n"
        )
    paras.append(
        f"## 박물관에서 절대 그냥 지나치면 안 되는 이유\n"
        f"{main}은 낡은 장식품이 아니라 당대의 기술, 미감, 사회 질서를 한 번에 압축한 증거입니다. "
        f"{main}을 볼 때는 색, 선, 비례, 손때, 수리 흔적을 함께 보세요. 그러면 {main}이 누구의 손을 거쳐 어떤 공간에 놓였는지 상상할 수 있습니다. "
        f"특히 {', '.join(keys)}는 검색과 기록 정리에 반드시 넣어야 할 말입니다. {main}을 다섯 번 이상 반복해 기억에 남기면, 다음 전시 관람에서 설명문보다 먼저 물건의 표정이 보일 것입니다. "
        f"오늘 콘텐츠의 결론은 간단합니다. {main}은 과거를 보존한 물건인 동시에 지금 우리의 취향을 다시 묻는 거울입니다.\n"
    )
    return "\n".join(paras)


def write_blog(out: Path, t: Topic) -> None:
    (out / "blog.md").write_text(blog_text(t), encoding="utf-8")
    titles = [f"{t.topic}, 예쁘다는 말로 끝내면 안 되는 이유", f"박물관에서 {t.topic}을 만나면 먼저 볼 3가지", f"{t.topic}에 숨은 한국사: 조용한 물건의 반전", f"당신이 몰랐던 {t.topic}의 진짜 쓰임", f"오늘 다시 보는 {t.topic}, 전통은 왜 힙할까"]
    (out / "titles.txt").write_text("\n".join(titles) + "\n", encoding="utf-8")


def write_social(out: Path, t: Topic) -> None:
    cards = [{"slide": i, "copy": c} for i, c in enumerate([f"{t.topic}, 그냥 예쁜 옛 물건일까요?", "정답은 아니요. 쓰임과 신분, 취향이 함께 담겼습니다.", "색과 형태는 시대의 기술력을 보여 줍니다.", "문양과 비례는 당시 사람들이 꿈꾼 아름다움입니다.", "박물관에서는 설명문보다 먼저 실루엣을 보세요.", f"저장해두고 다음 전시에서 {t.topic}을 찾아보세요."], 1)]
    (out / "instagram_cards.json").write_text(json.dumps(cards, ensure_ascii=False, indent=2), encoding="utf-8")
    tags = ["#한국사", "#전통문화", f"#{t.topic.replace(' ', '')}", "#박물관", "#국가유산", "#역사콘텐츠", "#전통물건", "#KoreanHistory", "#KCulture", "#문화유산", "#인문학", "#릴스", "#카드뉴스", "#역사스타그램", "#전시추천"]
    (out / "instagram_caption.md").write_text(f"{t.topic}을 보는 순간, 한국사는 더 이상 교과서 속 문장이 아닙니다. 저장하고 다음 전시에서 직접 확인해보세요.\n\n" + " ".join(tags) + "\n", encoding="utf-8")
    (out / "threads.md").write_text(dedent(f"""
    # 짧은 버전
    {t.topic}, 예쁜 옛 물건이라고만 보면 아깝습니다. 그 안에는 기술, 취향, 신분, 시대의 욕망이 함께 들어 있습니다.

    # 중간 버전
    박물관에서 {t.topic}을 만나면 색과 형태만 보지 말고 '누가 왜 썼을까'를 먼저 물어보세요. 물건 하나가 한국사의 생활감과 미감을 동시에 보여 줍니다.

    # 긴 버전
    {t.topic}은 조용하지만 강한 역사 자료입니다. 쓰임새, 재료, 문양, 보관 흔적을 차례로 보면 한 시대의 미감과 생활 방식이 드러납니다. 다음 전시에서는 설명문을 읽기 전에 10초만 형태를 관찰해보세요. 이야기가 달라집니다.
    """).strip()+"\n", encoding="utf-8")


def write_reels_and_prompts(out: Path, t: Topic) -> None:
    scenes = ["0-3초: 충격 질문 자막", "4-9초: 대표 이미지 클로즈업", "10-16초: 역사적 쓰임 설명", "17-23초: 디테일 확대", "24-30초: 저장·공유 CTA"]
    (out / "reels.md").write_text(f"# 30초 릴스 대본: {t.topic}\n" + "\n".join(f"- {s}" for s in scenes) + f"\n\n내레이션: {t.topic}은 단순한 전통 물건이 아닙니다. 형태와 쓰임을 보면 한국사의 취향과 기술이 보입니다. 다음 전시에서 꼭 찾아보세요.\n", encoding="utf-8")
    prompts = {"blog": f"Korean traditional object {t.topic}, museum lighting, elegant editorial photo", "instagram": f"six clean card news images about {t.topic}, Korean heritage mood", "reels": f"vertical 9:16 cinematic close-up of {t.topic}, warm light, Korean title space"}
    (out / "image_prompts.json").write_text(json.dumps(prompts, ensure_ascii=False, indent=2), encoding="utf-8")


def create_images(out: Path, t: Topic) -> None:
    imgdir = out / "images"; imgdir.mkdir(exist_ok=True)
    try:
        from PIL import Image, ImageDraw, ImageFont
        font = ImageFont.truetype("/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc", 64) if Path("/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc").exists() else ImageFont.load_default()
        for name, size in {"blog_cover.png": (1200, 630), "instagram_card.png": (1080, 1080), "reels_cover.png": (1080, 1920)}.items():
            im = Image.new("RGB", size, "#f3ead7"); d = ImageDraw.Draw(im)
            d.rectangle([40, 40, size[0]-40, size[1]-40], outline="#50321f", width=8)
            d.text((80, size[1]//2-80), t.topic, fill="#24160f", font=font)
            d.text((80, size[1]//2+10), "한국사와 전통 물건", fill="#6b442c", font=font)
            im.save(imgdir / name)
    except Exception as exc:
        logging.exception("FAILED image png generation: %s", exc)
        for name in ["blog_cover.svg", "instagram_card.svg", "reels_cover.svg"]:
            (imgdir/name).write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="1080"><rect width="100%" height="100%" fill="#f3ead7"/><text x="80" y="500" font-size="80">{html.escape(t.topic)}</text><text x="80" y="610" font-size="52">한국사와 전통 물건</text></svg>', encoding="utf-8")


def create_video(out: Path, t: Topic) -> None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        logging.warning("SKIP video: ffmpeg missing")
        return
    cover = out / "images" / "reels_cover.png"
    target = out / "reels_vertical.mp4"
    if cover.exists():
        cmd = [ffmpeg, "-y", "-loop", "1", "-i", str(cover), "-t", "30", "-vf", "scale=1080:1920,format=yuv420p", str(target)]
    else:
        font = "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc"
        vf = (
            "color=c=0xf3ead7:s=1080x1920:d=30,"
            "drawbox=x=40:y=40:w=1000:h=1840:color=0x50321f:t=8,"
            f"drawtext=fontfile='{font}':text='{t.topic}':x=80:y=850:fontsize=76:fontcolor=0x24160f,"
            f"drawtext=fontfile='{font}':text='한국사와 전통 물건':x=80:y=960:fontsize=52:fontcolor=0x6b442c,"
            "format=yuv420p"
        )
        cmd = [ffmpeg, "-y", "-f", "lavfi", "-i", vf, "-t", "30", str(target)]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def review(out: Path, t: Topic) -> None:
    links = "".join(f"<li><a href='{p.name}'>{p.name}</a></li>" for p in sorted(out.iterdir()) if p.is_file())
    (out / "review.html").write_text(f"<html><meta charset='utf-8'><title>{html.escape(t.topic)} review</title><body><h1>{html.escape(t.topic)} 검수</h1><ul>{links}</ul><iframe src='blog.md' style='width:100%;height:500px'></iframe></body></html>", encoding="utf-8")


def process(t: Topic) -> None:
    out = OUTPUT_DIR / slugify(t.topic); out.mkdir(parents=True, exist_ok=True)
    for name, func in [("research", write_research), ("blog", write_blog), ("social", write_social), ("reels_prompts", write_reels_and_prompts), ("images", create_images)]:
        safe_step(name, func, out, t)
    safe_step("video", create_video, out, t)
    safe_step("review", review, out, t)


def main() -> int:
    setup_logging()
    print(SYSTEM_STRUCTURE)
    topics = read_topics()
    if not topics:
        print("pending 주제가 없습니다.")
        return 0
    for t in topics:
        process(t)
        print(f"generated: output/{slugify(t.topic)}/review.html")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
