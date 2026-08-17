from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import typer

from .config import Settings
from .gemini import GeminiFallback
from .graph import run_crawl
from .storage import SQLiteStore


app = typer.Typer(
    help="Safco Dental product catalog extraction agent.",
    no_args_is_help=True,
)


@app.command("crawl")
def crawl(
    limit: int | None = typer.Option(
        None, min=1, help="Maximum products to process across configured categories."
    ),
) -> None:
    settings = Settings.from_env()
    if limit is not None:
        settings = replace(settings, max_products=limit)
    summary = run_crawl(settings)
    typer.echo(
        "Crawl finished: "
        f"{summary.products_persisted} persisted, "
        f"{summary.failed_urls} failed URLs, "
        f"{summary.duplicate_products} duplicates."
    )
    if summary.errors:
        typer.echo("Failures were recorded in the SQLite database.")


@app.command("healthcheck-gemini")
def healthcheck_gemini() -> None:
    settings = Settings.from_env()
    ok, message = GeminiFallback(
        settings.gemini_api_key, settings.gemini_model
    ).health_check()
    typer.echo(message)
    raise typer.Exit(code=0 if ok else 1)


@app.command("export")
def export() -> None:
    settings = Settings.from_env()
    settings.output_dir.mkdir(parents=True, exist_ok=True)
    with SQLiteStore(settings.database_path) as store:
        json_path = settings.output_dir / "products.json"
        csv_path = settings.output_dir / "products.csv"
        store.export_json(json_path)
        store.export_csv(csv_path)
    typer.echo(f"Exported {json_path} and {csv_path}.")


if __name__ == "__main__":
    app()
