"""Kiểm thử cấu hình dbt-postgres (src/dbt_dw) và Soda Core (src/etl/quality/soda)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
DBT_DIR = ROOT / "src" / "dbt_dw"
SODA_DIR = ROOT / "src" / "etl" / "quality" / "soda"

sys.path.insert(0, str(ROOT / "src" / "etl"))
import run_pipeline  # noqa: E402


def test_dbt_dw_config_and_marts_are_valid_and_isolated():
    project = yaml.safe_load((DBT_DIR / "dbt_project.yml").read_text(encoding="utf-8"))
    assert project["name"] == "eduvision_dw"
    assert project["models"]["eduvision_dw"]["marts"]["+schema"] == "dw_marts"
    assert project["models"]["eduvision_dw"]["marts"]["+materialized"] == "view"

    profiles_text = (DBT_DIR / "profiles.yml").read_text(encoding="utf-8")
    profiles = yaml.safe_load(profiles_text)
    dev_cfg = profiles["eduvision_dw"]["outputs"]["dev"]
    assert dev_cfg["schema"] == "dw_marts"
    assert "env_var('POSTGRES_PASSWORD'" in profiles_text

    sources = yaml.safe_load((DBT_DIR / "models" / "sources.yml").read_text(encoding="utf-8"))
    assert sources["sources"][0]["schema"] == "dw"
    table_names = {t["name"] for t in sources["sources"][0]["tables"]}
    assert {"fact_review", "fact_review_sentiment", "fact_platform_period", "dim_platform", "dim_aspect"} <= table_names

    schema_yml = yaml.safe_load((DBT_DIR / "models" / "marts" / "schema.yml").read_text(encoding="utf-8"))
    model_names = {m["name"] for m in schema_yml["models"]}
    assert model_names == {
        "mart_platform_overview",
        "mart_platform_monthly_kpi",
        "mart_aspect_summary",
        "mart_alert_summary",
    }
    for name in model_names:
        sql_path = DBT_DIR / "models" / "marts" / f"{name}.sql"
        assert sql_path.is_file()
        sql_text = sql_path.read_text(encoding="utf-8")
        assert "source('dw'" in sql_text


def test_soda_config_and_checks_are_valid_without_secrets():
    cfg_text = (SODA_DIR / "configuration.yml").read_text(encoding="utf-8")
    cfg = yaml.safe_load(cfg_text)
    ds = cfg["data_source eduvision_dw"]
    assert ds["type"] == "postgres"
    assert ds["schema"] == "dw"
    assert "${POSTGRES_PASSWORD}" in ds["password"]

    checks_text = (SODA_DIR / "checks.yml").read_text(encoding="utf-8")
    checks = yaml.safe_load(checks_text)
    assert "checks for fact_review" in checks
    assert "checks for fact_review_sentiment" in checks
    assert "checks for fact_platform_period" in checks
    assert "checks for dim_platform" in checks
    assert "checks for dim_aspect" in checks


def test_pipeline_skips_dbt_and_soda_gracefully_when_not_installed(monkeypatch):
    sys.path.insert(0, str(DBT_DIR))
    import run_dbt

    monkeypatch.setattr(run_dbt, "find_dbt", lambda: None)
    monkeypatch.setattr("importlib.util.find_spec", lambda _name: None)
    args = argparse.Namespace(env_file=None)
    summary: dict = {}
    assert run_pipeline.run_dbt_step(args, summary) == 0
    assert run_pipeline.run_soda_step(args, summary) == 0
    assert summary["dbt"].startswith("skipped")
    assert summary["soda"].startswith("skipped")
