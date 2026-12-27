"""Standalone NLLB-200 translation worker process.

PyTorch on Windows does not reliably return freed CPU tensor memory to the OS
(after a translation the backend process can keep ~3.5 GB committed even with
zero tensors alive). Running NLLB in its own process lets LIFEKEY reclaim all
of that memory by ending the worker, so a local Ollama LLM can load on 16 GB
machines. The parent talks JSON-lines over stdin/stdout.
"""
from __future__ import annotations

import json
import sys

from app.core.config import settings


def _load_model():
    import torch
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

    name = settings.NLLB_MODEL
    tok = AutoTokenizer.from_pretrained(name)
    try:
        model = AutoModelForSeq2SeqLM.from_pretrained(name, dtype=torch.float16)
    except TypeError:
        model = AutoModelForSeq2SeqLM.from_pretrained(name, torch_dtype=torch.float16)
    model.eval()
    return tok, model, torch


def main() -> None:
    tok = model = torch = None
    for raw in sys.stdin:
        raw = raw.strip()
        if not raw:
            continue
        try:
            req = json.loads(raw)
        except Exception:
            continue
        op = req.get("op", "translate")
        if op == "shutdown":
            break
        try:
            if model is None or tok is None:
                tok, model, torch = _load_model()
            if op == "warmup":
                sys.stdout.write(json.dumps({"ok": True, "warm": True}) + "\n")
                sys.stdout.flush()
                continue
            src = req["src"]
            tgt = req["tgt"]
            chunks = req["chunks"]
            tok.src_lang = src
            outputs: list[str] = []
            for chunk in chunks:
                inp = tok(chunk, return_tensors="pt", truncation=True, max_length=512)
                with torch.no_grad():
                    generated = model.generate(
                        **inp,
                        forced_bos_token_id=tok.convert_tokens_to_ids(tgt),
                        max_new_tokens=512,
                    )
                outputs.append(tok.batch_decode(generated, skip_special_tokens=True)[0])
            translated = " ".join(o.strip() for o in outputs if o.strip()).strip()
            sys.stdout.write(
                json.dumps({"ok": bool(translated), "translated": translated}, ensure_ascii=False) + "\n"
            )
            sys.stdout.flush()
        except Exception as exc:  # noqa: BLE001
            sys.stdout.write(
                json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False) + "\n"
            )
            sys.stdout.flush()


if __name__ == "__main__":
    main()
