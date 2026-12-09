#!/usr/bin/env python3
"""Store a local faster-whisper transcription; never download models."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('audio', type=Path)
    cli.add_argument('-o', '--output', required=True, type=Path)
    cli.add_argument('--model', default='base', help='cached model name or local directory')
    args = cli.parse_args()
    try:
        audio = args.audio.resolve(strict=True)
        if not audio.is_file() or not audio.stat().st_size:
            raise ValueError('expected nonempty audio')
        if args.output.exists() or args.output.is_symlink():
            raise ValueError('output already exists; use a new transcript path')
        from faster_whisper import WhisperModel
        model = WhisperModel(args.model, device='cpu', compute_type='int8', local_files_only=True)
        segments, info = model.transcribe(str(audio), language='ar', task='transcribe',
            initial_prompt='حكاية للأطفال بالدارجة الجزائرية.', vad_filter=True,
            condition_on_previous_text=False, beam_size=5)
        rows = []
        for s in segments:
            if s.text.strip():
                rows.append(dict(id=f'S{len(rows)+1:03}', start_s=round(s.start,3), end_s=round(s.end,3),
                    asr_raw=s.text, avg_logprob=round(s.avg_logprob,3), no_speech_probability=round(s.no_speech_prob,3),
                    needs_relisten=s.avg_logprob < -1.0 or s.no_speech_prob > .5))
        digest = sha256()
        with audio.open('rb') as data:
            for chunk in iter(lambda: data.read(1024*1024), b''):
                digest.update(chunk)
        result = dict(status='automatic-unverified' if rows else 'no-segments', language_forced='ar',
            dialect_confirmed=False, engine='faster-whisper (offline)', model=Path(args.model).name,
            source=audio.name, source_sha256=digest.hexdigest(), duration_s=round(info.duration,3), segments=rows)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open('x', encoding='utf-8') as out:
            json.dump(result, out, ensure_ascii=False, indent=2)
            out.write('\n')
        print(f'{args.output}: {len(rows)} segments, not corrected or dialect-verified')
        return 0 if rows else 2
    except ImportError:
        print('faster-whisper missing: use the existing Hermes/STT Python or supply a transcript.', file=sys.stderr)
    except Exception as err:
        print(f'Local transcription failed ({type(err).__name__}): {err}', file=sys.stderr)
    return 1


if __name__ == '__main__':
    sys.exit(main())
