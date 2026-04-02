---
name: lecture-video-maker
description: PPT + narration script input to auto-generate lecture video (MP4) with Korean subtitles. ElevenLabs TTS + DALL-E backgrounds + ffmpeg compositing.
---

# Lecture Video Maker Skill

PPT 파일 + 나레이션 스크립트(선택)를 입력받아 **한국어 자막이 번인된 강의 영상(MP4)**을 자동 생성한다.

## 전체 파이프라인

```
입력: PPT(.pptx) + 나레이션 원고(.md) (또는 PPT만)
  → [1] 나레이션 스크립트 추출/생성 (구어체)
  → [2] 입력 JSON 생성 (slides: title, bullets, script, image)
  → [3] 이미지 준비 (기존 PPT에서 추출 또는 DALL-E 배경 생성)
  → [4] PPT 슬라이드 생성 (다크 테마, 이미지 삽입 지원)
  → [5] 숫자→한글 전처리 + ElevenLabs TTS 음성 생성
  → [6] PowerPoint COM → PNG 이미지 변환
  → [7] SRT 자막 생성
  → [8] ffmpeg 영상 합성 (미세 줌 + 불렛 타이밍)
  → [9] ffmpeg 자막 번인 (한국어 자막 하드코딩)
  → 출력: MP4(자막번인) + PPTX + SRT + 음성
```

## 스크립트 위치

```
scripts/
├── config.py              # 전역 설정 (경로, 색상, ffmpeg, 해상도)
├── run.py                 # 메인 오케스트레이터
├── bg_generator.py        # DALL-E 배경 일러스트 생성
├── slide_maker.py         # python-pptx PPT 생성 (불렛순차 + 하이라이트)
├── make_ppt_with_images.py # PPT 생성 (사용자 이미지 삽입 지원, 단일 슬라이드)
├── tts_maker.py           # ElevenLabs/OpenAI TTS 음성 생성
├── num_to_korean.py       # 숫자→한글 읽기 변환 (TTS 전처리)
├── slide_to_image.py      # PowerPoint COM → PNG 변환
├── subtitle_maker.py      # SRT 자막 생성
├── video_composer.py      # ffmpeg 영상 합성 (줌 + 불렛 타이밍)
└── .env                   # API 키 (OPENAI, ELEVENLABS) — .env.example 참고
```

## 실행 순서 — Claude가 따라야 할 단계

### STEP 0: 사용자 입력 확인

사용자에게 다음을 확인한다:
- **PPT 파일 경로**: 기존 PPT(.pptx)가 있는지
- **나레이션 원고**: MD 파일이 있는지, 없으면 PPT에서 자동 생성
- **이미지 폴더**: PPT에 삽입할 이미지가 별도로 있는지
- **영상 길이 목표**: 대략 몇 분 분량인지
- **출력 폴더**: 결과물을 어디에 저장할지

### STEP 1: 나레이션 스크립트 준비

**경우 A — 나레이션 원고(.md)가 있는 경우:**
1. MD 파일을 읽는다
2. 슬라이드별 대본 구조를 파악한다
3. 구어체가 아니면 구어체로 변환한다

**경우 B — PPT만 있는 경우:**
1. PPT 파일을 python-pptx로 읽어 텍스트를 추출한다
2. 각 슬라이드의 제목, 불렛 포인트를 파악한다
3. 슬라이드별 구어체 나레이션 대본을 자동 생성한다

**대본 작성 핵심 규칙:**
- 학술체/딱딱한 말투 금지
- 실제 강의 현장의 구어체: "~거든요", "~잖아요", "~인데요", "한번 보시죠"
- 예시: "본 장에서는 ~을 설명합니다" → "자, 이번에는 ~에 대해 알아볼게요"
- 숫자는 아라비아 숫자로 작성 (num_to_korean.py가 자동 변환)
- 슬라이드당 대본 길이: 100~200자 (30~60초 분량)

### STEP 2: 입력 JSON 생성

작업 폴더에 강의 데이터 JSON을 생성한다:

```json
{
    "title": "강의 제목",
    "subtitle": "부제목 (선택)",
    "slides": [
        {
            "title": "슬라이드 제목",
            "bullets": ["항목1", "항목2", "항목3"],
            "script": "구어체 나레이션 대본...",
            "image": "사진파일명.png"
        }
    ]
}
```

- `image` 필드는 선택사항 (이미지가 있는 슬라이드만)
- `script`는 필수 (TTS가 읽을 대본)
- `bullets`는 슬라이드에 표시될 텍스트

### STEP 3: 기존 PPT에서 이미지 추출 (선택)

사용자가 기존 PPT에 삽입된 이미지를 활용하려면:

```python
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
import os

prs = Presentation("input.pptx")
img_dir = "extracted_images"
os.makedirs(img_dir, exist_ok=True)

for i, slide in enumerate(prs.slides):
    for shape in slide.shapes:
        if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
            image = shape.image
            ext = image.content_type.split("/")[-1]
            img_path = f"{img_dir}/slide_{i:03d}.{ext}"
            with open(img_path, "wb") as f:
                f.write(image.blob)
            print(f"Extracted: {img_path}")
```

추출한 이미지 파일명을 JSON의 `image` 필드에 매핑한다.

### STEP 4: PPT 생성

**방법 A — 이미지 포함 PPT (make_ppt_with_images.py 사용):**

사용자 이미지가 있을 때 사용. 단일 슬라이드 방식 (불렛 순차 등장 없음).

```bash
cd scripts
python make_ppt_with_images.py "../input/lecture.json" --images-dir "../images" --output "../output/lecture.pptx"
```

**방법 B — 파이프라인 기본 PPT (slide_maker.py 사용):**

DALL-E 배경 + 불렛 순차 등장 + 하이라이트 방식.
run.py가 자동으로 처리하므로 별도 실행 불필요.

### STEP 5: 파이프라인 실행

#### config.py 경로 수정

실행 전 반드시 config.py의 BASE_DIR을 작업 폴더에 맞게 수정한다:

```python
# config.py 수정 필요
BASE_DIR = Path("your_project_folder_path")
```

또는 run.py가 자동으로 output 폴더를 생성하므로, 입력 JSON 경로만 정확히 지정하면 된다.

#### 실행 명령어

```bash
cd scripts
PYTHONIOENCODING=utf-8 python run.py "input.json"
```

#### 옵션

```bash
# 기존 PPT 사용 (make_ppt_with_images.py로 직접 생성한 경우)
python run.py "input.json" --skip-ppt

# 기존 TTS 음성 재사용
python run.py "input.json" --skip-tts

# PPT + TTS 모두 스킵 (영상 합성만 다시)
python run.py "input.json" --skip-tts --skip-ppt
```

**중요**: make_ppt_with_images.py로 PPT를 직접 생성한 경우, 반드시 `--skip-ppt` 옵션을 사용한다.

### STEP 6: 자막 번인 (한국어 자막 하드코딩)

파이프라인 완료 후, SRT 자막을 영상에 직접 번인한다:

```bash
ffmpeg -y -i "output/lecture.mp4" \
  -vf "subtitles='output/lecture.srt':force_style='FontName=Malgun Gothic,FontSize=22,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,Outline=2,Shadow=1,BackColour=&H80000000,MarginV=40'" \
  -c:v libx264 -c:a copy "output/lecture_subtitled.mp4"
```

**Windows에서 경로에 콜론(:)이나 역슬래시(\)가 있으면** SRT 파일을 현재 디렉토리에 복사한 뒤 파일명만 지정한다:

```bash
cd output
cp "lecture.srt" "sub.srt"
ffmpeg -y -i "lecture.mp4" \
  -vf "subtitles=sub.srt:force_style='FontName=Malgun Gothic,FontSize=22,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,Outline=2,Shadow=1,BackColour=&H80000000,MarginV=40'" \
  -c:v libx264 -c:a copy "lecture_subtitled.mp4"
```

### STEP 7: 결과물 복사

최종 파일을 사용자 지정 폴더에 복사한다:
- `lecture_subtitled.mp4` — 자막 번인 영상
- `lecture.pptx` — PPT 슬라이드
- `lecture.srt` — SRT 자막 파일

## 숫자 읽기 변환 규칙 (num_to_korean.py)

TTS가 숫자를 정확히 읽도록 대본의 숫자를 한글로 자동 변환한다:

| 패턴 | 예시 | 변환 |
|------|------|------|
| 금액 (억/만/조) | `2600억원` | `이천육백억 원` |
| 소수점+단위 | `37.4%` | `삼십칠 점 사 퍼센트` |
| 정수+단위 | `180편` | `백팔십 편` |
| 연도 | `2024년` | `이천이십사 년` |
| 인원수 | `3명` | `삼 명` |

### 특수 읽기 규칙 (대본 작성 시 주의)

대본에서 직접 한글로 써야 하는 경우:
- **항공편 번호**: `KE123` → 대본에 "케이이 일이삼" 으로 직접 작성
- **전화번호**: `02-1234-5678` → "공이 일이삼사 오육칠팔" 직접 작성
- **고유어 수 (명수)**: "세 명", "다섯 가지" 등 고유어가 자연스러운 경우 직접 작성

## ElevenLabs TTS 설정

```
엔진: ElevenLabs (eleven_multilingual_v2)
Voice ID: .env 파일의 ELEVENLABS_VOICE_ID 참조
설정:
  - stability: 0.5
  - similarity_boost: 0.75
  - style: 0.0
  - use_speaker_boost: True
```

Voice ID를 변경하려면 `.env` 파일의 `ELEVENLABS_VOICE_ID` 값을 수정한다.
사용 가능한 음성 목록 확인:
```bash
python tts_maker.py
```

## 파이프라인 내부 동작 요약

| STEP | 동작 | 도구 | 출력 |
|------|------|------|------|
| 0 | 배경 일러스트 생성 (선택) | DALL-E 3 (1792x1024) | backgrounds/*.png |
| 1 | PPT 슬라이드 생성 | python-pptx | *.pptx |
| 2 | TTS 음성 생성 | ElevenLabs + 숫자변환 | audio/*.mp3 |
| 3 | 슬라이드 → 이미지 | PowerPoint COM | images/*.png (1920x1080) |
| 4 | SRT 자막 생성 | 대본+음성길이 계산 | *.srt |
| 5 | 영상 합성 | ffmpeg (줌+불렛타이밍) | *.mp4 |
| 6 | 자막 번인 | ffmpeg subtitles 필터 | *_subtitled.mp4 |

## 출력 폴더 구조

```
output/{lecture_title}/
├── {title}.mp4              ← 영상 (자막 없음)
├── {title}_subtitled.mp4    ← 최종 영상 (자막 번인)
├── {title}.pptx             ← PPT 슬라이드
├── {title}.srt              ← SRT 자막
├── backgrounds/              ← DALL-E 배경 이미지
├── audio/                    ← 슬라이드별 음성 (slide_000.mp3, ...)
├── images/                   ← 변환된 슬라이드 이미지
└── slide_info.json           ← 불렛 등장 정보
```

## 의존성

```
python-pptx       # PPT 생성/읽기
openai             # DALL-E 배경 생성 + OpenAI TTS (폴백)
requests           # HTTP 요청
mutagen            # MP3 길이 측정
python-dotenv      # .env 파일 로드
pywin32            # PowerPoint COM 자동화 (Windows 전용)
lxml               # PPT XML 조작
imageio-ffmpeg     # ffmpeg 내장 (또는 시스템 ffmpeg)
```

설치:
```bash
pip install python-pptx openai requests mutagen python-dotenv pywin32 lxml imageio-ffmpeg
```

추가 요구사항:
- **Windows + Microsoft PowerPoint** 설치 필수 (COM 자동화로 슬라이드→PNG 변환)
- **ffmpeg** 시스템 PATH에 있거나 imageio-ffmpeg 패키지 사용

## 트러블슈팅

| 문제 | 원인 | 해결 |
|------|------|------|
| 소리 안 남 | 오디오 포맷 불일치 | video_composer.py의 AUDIO_CHANNELS 확인 |
| 숫자 오독 | TTS가 숫자를 잘못 읽음 | num_to_korean.py 변환 규칙 추가하거나 대본에 한글로 직접 작성 |
| 이미지 변환 실패 | PowerPoint COM 연결 실패 | PowerPoint 앱이 열려있으면 닫고 재실행 |
| 배경 생성 실패 | DALL-E API 에러 | .env의 OPENAI_API_KEY 확인 |
| ElevenLabs 오류 | API key 만료/한도 초과 | .env의 ELEVENLABS_API_KEY 확인 |
| 자막 번인 실패 | ffmpeg subtitles 경로 문제 | SRT 파일을 현재 디렉토리에 복사 후 파일명만 지정 |
| `ModuleNotFoundError` | 파이썬 패키지 미설치 | `pip install` 명령으로 의존성 설치 |
