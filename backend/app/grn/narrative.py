"""Template narrative grounded only in computed scores."""

from __future__ import annotations

from app.grn.catalog import FATE_LABELS


def _pct(value: float) -> str:
    return f"{round(value * 100):d}"


def narrate(prediction: dict) -> dict[str, str]:
    primary = next(arm for arm in prediction["arms"] if arm["primary"])
    fate = FATE_LABELS[primary["top_fate"]]
    drivers = primary["drivers"]
    driver = drivers[0]["symbol"] if drivers else "—"
    targets = ", ".join(drivers[0]["targets"][:4]) if drivers else "—"
    stem = _pct(primary["scores"]["stemness"])
    diff = _pct(primary["scores"]["differentiation"])
    plast = _pct(primary["scores"]["plasticity"])
    prob = _pct(primary["top_probability"])
    control = next((arm for arm in prediction["arms"] if not arm["primary"]), None)
    contrast_en = ""
    contrast_fa = ""
    if control is not None:
        other = FATE_LABELS[control["top_fate"]]
        contrast_en = (
            f" The comparison arm «{control['name']}» is called {other['en']} "
            f"({_pct(control['top_probability'])}%)."
        )
        contrast_fa = (
            f" بازوی مقایسه «{control['name']}» با برچسب {other['fa']} "
            f"({_pct(control['top_probability'])}٪) است."
        )
    en = (
        f"At {primary['readout_h']:g} h in {prediction['species']} {prediction['cell_type']}, "
        f"the primary arm «{primary['name']}» is called {fate['en']} ({prob}%). "
        f"The strongest modeled driver is {driver}, acting through {targets}. "
        f"Axis scores: stemness {stem}%, differentiation {diff}%, plasticity {plast}%. "
        f"Confidence of this prior is {_pct(prediction['confidence'])}%."
        f"{contrast_en} {prediction['disclaimer_en']}"
    )
    fa = (
        f"در ساعت {primary['readout_h']:g} برای {prediction['cell_type']} "
        f"({ 'انسان' if prediction['species'] == 'human' else 'موش' })، "
        f"بازوی اصلی «{primary['name']}» با برچسب {fate['fa']} ({prob}٪) خوانده می‌شود. "
        f"قوی‌ترین محرک مدل {driver} است و از راه {targets} اثر می‌کند. "
        f"امتیاز محورها: بن‌سلولی {stem}٪، تمایز {diff}٪، پلاستیسیته {plast}٪. "
        f"اطمینان این پیشین {_pct(prediction['confidence'])}٪ است."
        f"{contrast_fa} {prediction['disclaimer_fa']}"
    )
    return {"en": en, "fa": fa, "source": "template"}
