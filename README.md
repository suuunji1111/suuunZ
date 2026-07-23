# suuunZ 콘텐츠 자동 제작 시스템

한국사와 전통 물건을 주제로 네이버 블로그, 인스타그램, Threads, 릴스 초안을 자동 생성합니다.

## 구조

- `topics/topics.csv`: `status`가 `pending`인 주제를 읽는 작업 큐
- `content_auto/pipeline.py`: 조사 계획, 블로그 원고, SNS 문구, 이미지, 영상, 검수 HTML 생성 파이프라인
- `output/<주제명>/`: 주제별 결과물 저장 위치
- `output/pipeline.log`: 실패 단계 로그. 실패가 있어도 가능한 다음 단계는 계속 진행합니다.

## 필요한 API 키

현재 구현은 API 키 없이 템플릿 기반으로 실행됩니다. 고품질 생성형 AI나 검색 API를 붙일 때는 `.env.example`의 키를 사용하세요.

- `OPENAI_API_KEY`: 원고·요약·이미지 생성 연동
- `NAVER_CLIENT_ID`, `NAVER_CLIENT_SECRET`: 네이버 검색 API 출처 수집
- `SERPAPI_API_KEY`: 검색 결과 수집 대체 수단
- `STABILITY_API_KEY`: 외부 이미지 생성
- `RUNWAY_API_KEY`: 외부 영상 생성

## 실행

```bash
python run.py
```

선택 사항:

```bash
python -m pip install -r requirements.txt
```

Pillow가 있으면 한글 제목이 합성된 PNG를 만들고, `ffmpeg`가 있으면 30초 세로형 MP4를 생성합니다. 없으면 로그에 기록하고 나머지 결과물은 계속 생성합니다.
