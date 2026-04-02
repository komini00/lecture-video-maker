"""TTS 음성 생성 모듈 — OpenAI / ElevenLabs 지원"""
import os
import requests
from pathlib import Path
from mutagen.mp3 import MP3

from config import TTS_MODEL, TTS_VOICE, TTS_SPEED
from num_to_korean import number_to_korean

# ── ElevenLabs 설정 (환경변수에서 로드) ──
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY", "")
ELEVENLABS_VOICE_ID = os.getenv("ELEVENLABS_VOICE_ID", "")

# ── 엔진 선택: "elevenlabs" 또는 "openai" ──
TTS_ENGINE = os.getenv("TTS_ENGINE", "elevenlabs" if ELEVENLABS_API_KEY else "openai")


def get_elevenlabs_voices() -> list[dict]:
    """ElevenLabs 사용 가능한 음성 목록 조회"""
    resp = requests.get(
        "https://api.elevenlabs.io/v1/voices",
        headers={"xi-api-key": ELEVENLABS_API_KEY}
    )
    if resp.status_code == 200:
        voices = resp.json().get("voices", [])
        for v in voices:
            print(f"  - {v['name']} (id: {v['voice_id']}, category: {v.get('category','')})")
        return voices
    else:
        print(f"[ERROR] ElevenLabs voices API: {resp.status_code} {resp.text[:200]}")
        return []


def generate_speech_elevenlabs(text: str, output_path: Path, voice_id: str = None) -> dict:
    """ElevenLabs TTS API로 음성 생성"""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    vid = voice_id or ELEVENLABS_VOICE_ID
    if not vid:
        # voice_id가 없으면 기본 한국어 음성 사용
        voices = get_elevenlabs_voices()
        if voices:
            vid = voices[0]["voice_id"]
        else:
            raise ValueError("ElevenLabs voice_id가 설정되지 않았습니다.")

    import urllib3
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    resp = requests.post(
        f"https://api.elevenlabs.io/v1/text-to-speech/{vid}",
        headers={
            "xi-api-key": ELEVENLABS_API_KEY,
            "Content-Type": "application/json"
        },
        json={
            "text": text,
            "model_id": "eleven_multilingual_v2",
            "voice_settings": {
                "stability": 0.5,
                "similarity_boost": 0.95,
                "style": 0.0,
                "use_speaker_boost": True
            }
        },
        verify=False
    )

    if resp.status_code != 200:
        print(f"[ERROR] ElevenLabs TTS: {resp.status_code} {resp.text[:200]}")
        raise RuntimeError(f"ElevenLabs API 에러: {resp.status_code}")

    with open(output_path, "wb") as f:
        f.write(resp.content)

    audio = MP3(str(output_path))
    duration = audio.info.length
    print(f"[TTS:ElevenLabs] {output_path.name} - {duration:.1f}s")
    return {"path": output_path, "duration": duration}


def generate_speech_openai(text: str, output_path: Path, voice: str = None) -> dict:
    """OpenAI TTS API로 음성 생성"""
    from openai import OpenAI
    client = OpenAI()

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    response = client.audio.speech.create(
        model=TTS_MODEL,
        voice=voice or TTS_VOICE,
        input=text,
        speed=TTS_SPEED,
        response_format="mp3"
    )
    response.stream_to_file(str(output_path))

    audio = MP3(str(output_path))
    duration = audio.info.length
    print(f"[TTS:OpenAI] {output_path.name} - {duration:.1f}s")
    return {"path": output_path, "duration": duration}


def generate_speech(text: str, output_path: Path, voice: str = None) -> dict:
    """설정된 엔진으로 음성 생성 (숫자→한글 전처리 포함)"""
    # 숫자를 한글 읽기로 변환 (TTS 오독 방지)
    text = number_to_korean(text)

    if TTS_ENGINE == "elevenlabs":
        return generate_speech_elevenlabs(text, output_path, voice_id=voice)
    else:
        return generate_speech_openai(text, output_path, voice=voice)


def generate_all_speeches(scripts: list[str], output_dir: Path) -> list[dict]:
    """슬라이드별 대본 리스트를 음성 파일로 일괄 변환"""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    results = []
    for i, script in enumerate(scripts):
        if not script.strip():
            continue
        out_path = output_dir / f"slide_{i:03d}.mp3"
        info = generate_speech(script, out_path)
        results.append(info)

    total = sum(r["duration"] for r in results)
    print(f"[TTS] {len(results)}files, total {total:.1f}s ({total/60:.1f}min)")
    return results


if __name__ == "__main__":
    print("=== ElevenLabs 음성 목록 ===")
    get_elevenlabs_voices()
