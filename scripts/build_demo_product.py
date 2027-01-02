from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path
from typing import Any

from business.pipeline import BusinessPipeline


def build_demo_product(output_path: str | Path) -> dict[str, Any]:
    """Build a fictional Polish demo through the real Product Factory pipeline."""
    output = Path(output_path).expanduser()
    if output.name in {"", ".", ".."}:
        raise ValueError("Ścieżka wyjściowa paczki jest nieprawidłowa.")
    if output.is_symlink() or output.exists():
        raise FileExistsError("Plik wyjściowy już istnieje lub jest dowiązaniem symbolicznym.")
    output.parent.mkdir(parents=True, exist_ok=True)
    # Resolve parent aliases once, then create the final entry without replacing
    # a file that another process may have created during package generation.
    output = output.parent.resolve(strict=True) / output.name

    with tempfile.TemporaryDirectory(prefix="astra-demo-product-") as temporary:
        root = Path(temporary)
        workspace = root / "workspace"
        pipeline = BusinessPipeline(root / "astra.db", workspace=workspace)
        product_id = pipeline.create_product(
            "Northline Home — opieka nad domem",
            "Fikcyjna koncepcja strony lokalnej firmy usługowej. Wszystkie dane, usługi i treści są przykładowe.",
        )
        pipeline.advance_product(product_id)  # scoped
        pipeline.advance_product(product_id)  # building
        artifact = pipeline.build_static_application(
            product_id,
            {
                "schema_version": 1,
                "language": "pl",
                "title": "Northline Home",
                "description": (
                    "Northline Home to fikcyjna marka przygotowana jako demonstracja. "
                    "Przed wykorzystaniem strony dla prawdziwej firmy należy potwierdzić zakres usług, "
                    "obszar działania, dane kontaktowe i wszystkie informacje prawne."
                ),
                "theme": "friendly",
                "pages": [
                    {
                        "id": "start",
                        "title": "Twój dom w dobrych rękach",
                        "intro": "Poznaj przykładową ofertę opieki nad domem.",
                        "sections": [
                            {"heading": "Naprawy i konserwacja", "body": "Przykładowe drobne naprawy i planowe przeglądy.", "bullets": ["Prace konserwacyjne", "Lista usterek"]},
                            {"heading": "Ulepszenia domu", "body": "Fikcyjne pomysły na wygodniejszą przestrzeń.", "bullets": ["Konsultacje projektu"]},
                        ],
                    },
                    {
                        "id": "about",
                        "title": "O Northline Home",
                        "intro": "To demonstracyjny projekt bez prawdziwych klientów i referencji.",
                        "sections": [
                            {"heading": "Przykładowy proces", "body": "Zakres i termin każdej prawdziwej usługi wymagają osobnego potwierdzenia.", "bullets": ["Brief", "Wycena", "Akceptacja zakresu"]},
                        ],
                    },
                ],
                "cta": {"label": "Porozmawiajmy o potrzebach", "href": "#contact"},
            },
        )
        pipeline.advance_product(product_id, qa_notes="Wstępny przegląd treści i zakresu zakończony.")
        pipeline.advance_product(product_id, qa_notes="Artefakt przeszedł automatyczną kontrolę statycznego HTML.")

        package_relative = pipeline.create_delivery_package_v2(product_id)
        verification = pipeline.verify_delivery_package_v2(product_id)
        if verification.get("passed") is not True:
            raise RuntimeError("Weryfikacja paczki demo nie zakończyła się sukcesem.")
        if "assets/application-manifest.json" not in verification.get("entries", []):
            raise RuntimeError("Paczka demo nie zawiera manifestu wygenerowanej aplikacji.")
        source = workspace / package_relative
        if not source.is_file() or source.is_symlink():
            raise RuntimeError("Pipeline nie utworzył bezpiecznej paczki demo.")

        temporary_output: Path | None = None
        try:
            with source.open("rb") as input_stream, tempfile.NamedTemporaryFile(
                dir=output.parent, prefix="." + output.name + ".", suffix=".tmp", delete=False
            ) as output_stream:
                temporary_output = Path(output_stream.name)
                shutil.copyfileobj(input_stream, output_stream, length=1024 * 1024)
                output_stream.flush()
                os.fsync(output_stream.fileno())
            # Hard-link creation is atomic and fails if output already exists;
            # unlike os.replace(), it cannot overwrite a concurrent user's file.
            os.link(temporary_output, output)
            temporary_output.unlink()
        except Exception:
            if temporary_output is not None:
                temporary_output.unlink(missing_ok=True)
            raise

    package_bytes = output.read_bytes()
    return {
        "product_id": product_id,
        "package_path": str(output),
        "bytes": len(package_bytes),
        "sha256": hashlib.sha256(package_bytes).hexdigest(),
        "verified": True,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a fictional Astra customer demo through Product Factory.")
    parser.add_argument("--output", type=Path, default=Path("dist/astra-demo-product.zip"))
    args = parser.parse_args()
    result = build_demo_product(args.output)
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
