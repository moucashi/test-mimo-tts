from __future__ import annotations

import argparse
import base64
import mimetypes
import os
import sys
import uuid
import wave
from datetime import datetime
from pathlib import Path
from typing import Any

DEFAULT_BASE_URL = "https://api.xiaomimimo.com/v1"
DEFAULT_MODEL = "mimo-v2.5-tts"
VOICE_DESIGN_MODEL = "mimo-v2.5-tts-voicedesign"
VOICE_CLONE_MODEL = "mimo-v2.5-tts-voiceclone"
STREAM_SAMPLE_RATE = 24000


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    validate_args(args)

    if not args.text and not args.optimize_text_preview:
        raise CliError("请通过 --text 提供要合成的文本，或为音色设计启用 --optimize-text-preview。")

    model = choose_model(args)
    request = build_request(args, model)
    output = resolve_output_path(args)

    if args.dry_run:
        print_request_summary(args.base_url, model, request, output)
        return 0

    output.parent.mkdir(parents=True, exist_ok=True)

    api_key = os.environ.get(args.api_key_env)
    if not api_key:
        raise CliError(f"未找到环境变量 {args.api_key_env}，请先设置 MiMo API Key。")

    try:
        from openai import OpenAI
    except ImportError as exc:
        raise CliError("缺少 openai 依赖，请先运行 uv sync。") from exc

    client = OpenAI(api_key=api_key, base_url=args.base_url)

    if args.stream:
        synthesize_stream(client, request, output, verbose=args.verbose)
    else:
        synthesize_once(client, request, output)

    print(f"音频已保存：{output}")
    return 0


def run(argv: list[str] | None = None) -> int:
    try:
        return main(argv)
    except CliError as error:
        print(f"错误：{error}", file=sys.stderr)
        return 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mimo-tts-demo",
        description="调用 Xiaomi MiMo TTS 生成音频文件的命令行 demo。",
    )
    parser.add_argument("--text", default="", help="要合成的文本，会放入 assistant 消息。")
    parser.add_argument(
        "--output",
        default=None,
        help="输出音频路径；省略时自动生成文件名。",
    )
    parser.add_argument(
        "--style",
        default="",
        help="语气、情绪、语速等控制说明，会放入 user 消息且不会被朗读。",
    )
    parser.add_argument(
        "--voice",
        default="mimo_default",
        help="内置音色 ID，仅用于 mimo-v2.5-tts，默认 mimo_default。",
    )
    parser.add_argument(
        "--voice-description",
        default="",
        help="音色设计描述；传入后默认使用 mimo-v2.5-tts-voicedesign。",
    )
    parser.add_argument(
        "--voice-sample",
        type=Path,
        help="音色克隆参考音频，支持 .mp3 或 .wav；传入后默认使用 mimo-v2.5-tts-voiceclone。",
    )
    parser.add_argument(
        "--model",
        default="",
        help="覆盖模型 ID；默认根据参数选择内置音色、音色设计或音色克隆模型。",
    )
    parser.add_argument(
        "--format",
        choices=("wav", "mp3"),
        default="wav",
        help="非流式输出格式，默认 wav。",
    )
    parser.add_argument(
        "--stream",
        action="store_true",
        help="启用流式合成；请求 pcm16 并保存为 24kHz 单声道 WAV。",
    )
    parser.add_argument(
        "--optimize-text-preview",
        action="store_true",
        help="音色设计模型的文本智能润色开关；启用后可省略 --text。",
    )
    parser.add_argument(
        "--base-url",
        default=os.environ.get("MIMO_BASE_URL", DEFAULT_BASE_URL),
        help="MiMo OpenAI 兼容接口地址，默认读取 MIMO_BASE_URL。",
    )
    parser.add_argument(
        "--api-key-env",
        default="MIMO_API_KEY",
        help="保存 API Key 的环境变量名，默认 MIMO_API_KEY。",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="只打印请求摘要，不调用接口。",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="打印流式音频分片大小等调试信息。",
    )
    return parser


def choose_model(args: argparse.Namespace) -> str:
    if args.model:
        return args.model
    if args.voice_sample:
        return VOICE_CLONE_MODEL
    if args.voice_description:
        return VOICE_DESIGN_MODEL
    return DEFAULT_MODEL


def validate_args(args: argparse.Namespace) -> None:
    if args.voice_description and args.voice_sample:
        raise CliError("--voice-description 和 --voice-sample 不能同时使用。")

    if args.optimize_text_preview:
        target_model = args.model or choose_model(args)
        if target_model != VOICE_DESIGN_MODEL:
            raise CliError("--optimize-text-preview 仅适用于 mimo-v2.5-tts-voicedesign。")


def build_request(args: argparse.Namespace, model: str) -> dict[str, Any]:
    messages: list[dict[str, str]] = []

    user_content = args.voice_description or args.style
    if user_content or model in {VOICE_DESIGN_MODEL, VOICE_CLONE_MODEL}:
        messages.append({"role": "user", "content": user_content})

    if args.text:
        messages.append({"role": "assistant", "content": args.text})

    audio: dict[str, Any] = {
        "format": "pcm16" if args.stream else args.format,
    }

    if args.voice_sample:
        audio["voice"] = encode_voice_sample(args.voice_sample)
    elif model == DEFAULT_MODEL:
        audio["voice"] = args.voice

    if args.optimize_text_preview:
        audio["optimize_text_preview"] = True

    return {
        "model": model,
        "messages": messages,
        "audio": audio,
        "stream": args.stream,
    }


def resolve_output_path(args: argparse.Namespace) -> Path:
    if args.output:
        return Path(args.output)

    extension = "wav" if args.stream else args.format
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    suffix = uuid.uuid4().hex[:8]
    return Path(f"mimo-tts-{timestamp}-{suffix}.{extension}")


def synthesize_once(client: Any, request: dict[str, Any], output: Path) -> None:
    response = client.chat.completions.create(**request)
    message = get_field(get_field(response, "choices")[0], "message")
    audio = get_field(message, "audio")
    audio_data = get_field(audio, "data")

    if not audio_data:
        finish_reason = get_field(get_field(response, "choices")[0], "finish_reason")
        raise CliError(f"响应中没有音频数据，finish_reason={finish_reason!r}。")

    output.write_bytes(base64.b64decode(audio_data))


def synthesize_stream(
    client: Any,
    request: dict[str, Any],
    output: Path,
    *,
    verbose: bool,
) -> None:
    stream = client.chat.completions.create(**request)
    pcm = bytearray()

    for chunk in stream:
        choices = get_field(chunk, "choices") or []
        if not choices:
            continue

        delta = get_field(choices[0], "delta")
        audio = get_field(delta, "audio")
        audio_data = get_field(audio, "data")
        if not audio_data:
            continue

        pcm_bytes = base64.b64decode(audio_data)
        pcm.extend(pcm_bytes)
        if verbose:
            print(f"收到音频分片：{len(pcm_bytes)} bytes")

    if not pcm:
        raise CliError("流式响应中没有音频数据。")

    write_pcm16_wav(output, bytes(pcm), sample_rate=STREAM_SAMPLE_RATE)


def encode_voice_sample(path: Path) -> str:
    if not path.exists():
        raise CliError(f"参考音频不存在：{path}")
    if path.suffix.lower() not in {".mp3", ".wav"}:
        raise CliError("参考音频仅支持 .mp3 或 .wav。")

    mime_type = mimetypes.guess_type(path.name)[0]
    if path.suffix.lower() == ".mp3":
        mime_type = mime_type or "audio/mpeg"
    elif path.suffix.lower() == ".wav":
        mime_type = mime_type or "audio/wav"

    payload = base64.b64encode(path.read_bytes()).decode("utf-8")
    return f"data:{mime_type};base64,{payload}"


def write_pcm16_wav(output: Path, pcm: bytes, *, sample_rate: int) -> None:
    with wave.open(str(output), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(pcm)


def get_field(value: Any, name: str) -> Any:
    if value is None:
        return None
    if isinstance(value, dict):
        return value.get(name)
    return getattr(value, name, None)


def print_request_summary(
    base_url: str,
    model: str,
    request: dict[str, Any],
    output: Path,
) -> None:
    print(f"接口地址：{base_url}")
    print(f"模型：{model}")
    print(f"输出路径：{output}")
    print(f"消息数：{len(request['messages'])}")
    print(f"音频格式：{request['audio']['format']}")
    print(f"流式输出：{request['stream']}")
    if "voice" in request["audio"]:
        voice = request["audio"]["voice"]
        if isinstance(voice, str) and voice.startswith("data:"):
            print("音色：本地参考音频（已转为 data URI）")
        else:
            print(f"音色：{voice}")


class CliError(RuntimeError):
    pass


if __name__ == "__main__":
    raise SystemExit(run())
