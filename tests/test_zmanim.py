"""Test Zmanim objects."""

import datetime as dt
import logging
import sys
from typing import cast

import pytest
from hypothesis import given, strategies

from hdate import MeasurementType, ZmanBaseConfig, Zmanim, ZmanPresets
from hdate.location import Location
from hdate.translator import Language, set_language

_ASTRAL = "astral" in sys.modules

NYC_LAT = 40.7128
NYC_LNG = -74.0060


def compare_dates(
    date1: dt.datetime | None, date2: dt.datetime | None, grace: int = 0
) -> None:
    """Compare 2 dates to be more or less equal."""
    if not (date1 or date2):
        assert date1 == date2
    else:
        _grace = 5 if (not _ASTRAL and grace == 0) else grace
        grace_td = dt.timedelta(minutes=_grace)
        assert date1 is not None
        assert date2 is not None
        assert date1 - grace_td <= date2 <= date1 + grace_td


def compare_times(time1: dt.time, time2: dt.time, grace: int = 0) -> None:
    """Compare times to be equal."""
    compare_dates(
        dt.datetime.combine(dt.date.today(), time1),
        dt.datetime.combine(dt.date.today(), time2),
        grace,
    )


def test_bad_date() -> None:
    """Check that a bad value argument to zmanim raises an error"""
    with pytest.raises(TypeError):
        Zmanim(date="bad value")  # type: ignore


@given(
    this_date=strategies.dates(
        min_value=dt.date(1800, 1, 1), max_value=dt.date(3000, 1, 1)
    ).filter(lambda d: not (d.month == 2 and d.day == 29)),
    year_diff=strategies.integers(min_value=0, max_value=200),
)
def test_same_doy_is_equal(this_date: dt.date, year_diff: int) -> None:
    """Test two doy to have equal zmanim."""
    other_date = dt.date(year_diff + this_date.year, this_date.month, this_date.day)
    this_zmanim = Zmanim(this_date).zmanim
    other_zmanim = Zmanim(other_date).zmanim
    grace = 10
    for name, zman in this_zmanim.items():
        other = other_zmanim[name]
        assert zman.minutes - grace <= other.minutes <= zman.minutes + grace, zman.name


@pytest.mark.parametrize(
    "location, result",
    [("London", dt.time(21, 22)), ("Punta Arenas", dt.time(17, 31))],
    indirect=["location"],
)
def test_extreme_zmanim(location: Location, result: dt.time) -> None:
    """Test that Zmanim north to 50 degrees latitude is correct."""
    day = dt.date(2024, 6, 18)
    compare_times(
        Zmanim(date=day, location=location).shkia.local.time(), result, grace=5
    )


@pytest.mark.skipif(not _ASTRAL, reason="Altitude is only used in Astral transit mode")
def test_altitude_affects_astral_zmanim() -> None:
    """Higher altitude should advance sunrise and delay sunset."""
    day = dt.date.today()
    sea_level = Location(altitude=0)
    high_altitude = Location()

    sea_level_zmanim = Zmanim(date=day, location=sea_level)
    high_altitude_zmanim = Zmanim(date=day, location=high_altitude)

    assert high_altitude_zmanim.netz_hachama.local < sea_level_zmanim.netz_hachama.local
    assert high_altitude_zmanim.shkia.local > sea_level_zmanim.shkia.local


# Times are assumed for NYC.
CANDLES_TEST = [
    (dt.datetime(2018, 9, 7, 13, 1), 18, dt.datetime(2018, 9, 7, 19, 0), False),
    (dt.datetime(2018, 9, 7, 19, 4), 18, dt.datetime(2018, 9, 7, 19, 0), True),
    (dt.datetime(2018, 9, 8, 13, 1), 18, None, True),
    (dt.datetime(2018, 9, 19, 22, 1), 18, None, False),
    (dt.datetime(2018, 9, 9, 16, 1), 20, dt.datetime(2018, 9, 9, 18, 55), False),
    (dt.datetime(2018, 9, 9, 19, 30), 18, dt.datetime(2018, 9, 9, 18, 57), True),
    # Candle lighting matches the time that would be havdalah.
    (dt.datetime(2018, 9, 10, 8, 1), 18, dt.datetime(2018, 9, 10, 19, 55), True),
    (dt.datetime(2018, 9, 10, 20, 20), 18, dt.datetime(2018, 9, 10, 19, 55), True),
]


@pytest.mark.parametrize(
    ["now", "offset", "candle_lighting", "melacha_assur"], CANDLES_TEST
)
@pytest.mark.parametrize("location", ["New York"], indirect=True)
def test_candle_lighting(
    now: dt.datetime,
    offset: int,
    candle_lighting: dt.datetime | None,
    melacha_assur: bool,
    location: Location,
) -> None:
    """Test candle lighting values."""
    # Use a constant offset for Havdalah for unit test stability.
    zmanim = Zmanim(
        date=now.date(),
        location=location,
        candle_lighting_offset=offset,
        havdalah_offset=42,
    )
    actual = zmanim.candle_lighting
    if actual is not None:
        actual = actual.replace(tzinfo=None)
    compare_dates(actual, candle_lighting)
    assert zmanim.issur_melacha_in_effect(now) == melacha_assur


# Times are assumed for NYC.
HAVDALAH_TEST = [
    (dt.datetime(2018, 9, 7, 13, 1), 42, None, False),
    (dt.datetime(2018, 9, 7, 20, 1), 42, None, True),
    (dt.datetime(2018, 9, 8, 13, 1), 42, dt.datetime(2018, 9, 8, 19, 59), True),
    (dt.datetime(2018, 9, 8, 13, 1), 0, dt.datetime(2018, 9, 8, 19, 58), True),
    (dt.datetime(2018, 9, 19, 22, 1), 18, dt.datetime(2018, 9, 19, 19, 16), False),
    (dt.datetime(2018, 9, 9, 16, 1), 0, None, False),
    (dt.datetime(2018, 9, 9, 19, 30), 0, None, True),
    (dt.datetime(2018, 9, 11, 16, 1), 0, dt.datetime(2018, 9, 11, 19, 53), True),
    # No havdalah in the middle of Yom Tov.
    (dt.datetime(2018, 9, 10, 8, 1), 0, None, True),
    (dt.datetime(2018, 9, 10, 20, 20), 0, None, True),
]


@pytest.mark.parametrize(["now", "offset", "havdalah", "melacha_assur"], HAVDALAH_TEST)
@pytest.mark.parametrize("location", ["New York"], indirect=True)
def test_havdalah(
    now: dt.datetime,
    offset: int,
    havdalah: dt.datetime | None,
    melacha_assur: bool,
    location: Location,
) -> None:
    """Test havdalah times."""
    zmanim = Zmanim(date=now.date(), location=location, havdalah_offset=offset)
    actual = zmanim.havdalah
    if actual is not None:
        actual = actual.replace(tzinfo=None)
    compare_dates(actual, havdalah)
    assert zmanim.issur_melacha_in_effect(now) == melacha_assur


# Times are assumed for NYC.
MOTZEI_SHABBAT_CHAG_TEST = [
    (dt.datetime(2018, 9, 7, 13, 1), 42, False),
    (dt.datetime(2018, 9, 7, 20, 1), 42, False),
    (dt.datetime(2018, 9, 8, 13, 1), 42, False),
    (dt.datetime(2018, 9, 8, 22, 1), 0, True),
    (dt.datetime(2018, 9, 9, 16, 1), 0, False),
    (dt.datetime(2018, 9, 9, 19, 30), 0, False),
    (dt.datetime(2018, 9, 10, 16, 1), 0, False),
    (dt.datetime(2018, 9, 10, 19, 30), 0, False),
    (dt.datetime(2018, 9, 11, 16, 1), 0, False),
    (dt.datetime(2018, 9, 11, 20, 1), 0, True),
    (dt.datetime(2018, 9, 19, 22, 1), 18, True),
]


@pytest.mark.parametrize(
    ["now", "offset", "motzei_shabbat_chag"], MOTZEI_SHABBAT_CHAG_TEST
)
@pytest.mark.parametrize("location", ["New York"], indirect=True)
def test_motzei_shabbat_chag(
    now: dt.datetime, offset: int, motzei_shabbat_chag: bool, location: Location
) -> None:
    """Test motzei shabbat chag boolean is correct."""
    # Use a constant offset for Havdalah for unit test stability.
    zmanim = Zmanim(date=now.date(), location=location, havdalah_offset=offset)
    assert zmanim.motzei_shabbat_chag(now) == motzei_shabbat_chag


# Times are assumed for NYC.
EREV_SHABBAT_CHAG_TEST = [
    (dt.datetime(2018, 9, 7, 13, 1), 42, True),  # fri
    (dt.datetime(2018, 9, 7, 20, 1), 42, False),
    (dt.datetime(2018, 9, 8, 13, 1), 42, False),  # sat
    (dt.datetime(2018, 9, 8, 20, 1), 0, False),
    (dt.datetime(2018, 9, 9, 16, 1), 0, True),  # erev rosh hashana
    (dt.datetime(2018, 9, 9, 19, 30), 0, False),
    (dt.datetime(2018, 9, 10, 16, 1), 0, False),  # rosh hashana I
    (dt.datetime(2018, 9, 10, 19, 30), 0, False),
    (dt.datetime(2018, 9, 11, 16, 1), 0, False),  # rosh hashana II
    (dt.datetime(2018, 9, 11, 20, 1), 0, False),
    (dt.datetime(2018, 9, 18, 13, 1), 18, True),  # erev yom kipur
    (dt.datetime(2018, 9, 18, 22, 1), 18, False),
    (dt.datetime(2018, 9, 19, 13, 1), 18, False),
    (dt.datetime(2018, 9, 19, 22, 1), 18, False),
]


@pytest.mark.parametrize(["now", "offset", "erev_shabbat_chag"], EREV_SHABBAT_CHAG_TEST)
@pytest.mark.parametrize("location", ["New York"], indirect=True)
def test_erev_shabbat_hag(
    now: dt.datetime, offset: int, erev_shabbat_chag: bool, location: Location
) -> None:
    """Test erev shabbat chag boolean is correct."""
    # Use a constant offset for Havdalah for unit test stability.
    zmanim = Zmanim(date=now.date(), location=location, havdalah_offset=offset)
    assert zmanim.erev_shabbat_chag(now) == erev_shabbat_chag


@pytest.mark.parametrize("location", ["New York"], indirect=True)
def test_candle_lighting_erev_shabbat_and_shabbat_are_yom_tov(
    location: Location,
) -> None:
    """Friday is Yom Tov and so is Shabbat (diaspora Shavuot 5786): Shabbat
    candles are still lit before sunset, not after nightfall."""
    zman = Zmanim(
        date=dt.date(2026, 5, 22), location=location, candle_lighting_offset=18
    )
    assert zman.candle_lighting == zman.shkia.local - dt.timedelta(minutes=18)


@pytest.mark.parametrize("location", ["Melbourne", "Kiritimati"], indirect=True)
def test_morning_zmanim_on_requested_local_date(location: Location) -> None:
    """Keep far-east zmanim on the requested local date with either algorithm."""
    day = dt.date(2026, 6, 21)
    zmanim = Zmanim(date=day, location=location)

    for name in ("alot_hashachar", "netz_hachama", "chatzot_hayom", "shkia"):
        assert getattr(zmanim, name).local.date() == day, name
    assert zmanim.netz_hachama.local < zmanim.chatzot_hayom.local < zmanim.shkia.local


@pytest.mark.parametrize("location", ["Jerusalem"], indirect=True)
def test_proportional_hour_is_not_rounded(location: Location) -> None:
    """Sha'ah zmanit is 1/12 of the day, not floored to whole minutes."""
    zmanim = Zmanim(date=dt.date(2026, 3, 27), location=location)
    sunrise, sunset = zmanim.netz_hachama.local, zmanim.shkia.local
    expected = sunrise + (sunset - sunrise) * 9.5 / 12
    assert abs((zmanim.mincha_ketana.local - expected).total_seconds()) <= 1


@pytest.mark.parametrize("location", ["New York"], indirect=True)
def test_candle_lighting_erev_shabbat_is_yom_tov(location: Location) -> None:
    """Test for candle lighting when erev shabbat is yom tov"""
    day = dt.date(2024, 10, 18)
    if _ASTRAL:
        actual_candle_lighting = dt.datetime(
            2024, 10, 18, 17, 52, 00, tzinfo=cast(dt.tzinfo, location.timezone)
        )
    else:
        actual_candle_lighting = dt.datetime(
            2024, 10, 18, 17, 53, 00, tzinfo=cast(dt.tzinfo, location.timezone)
        )
    zman = Zmanim(date=day, location=location, candle_lighting_offset=18)
    assert zman.candle_lighting == actual_candle_lighting


@given(name=strategies.text().filter(lambda s: s not in dir(Zmanim())))
def test_non_existing_attribute(name: str) -> None:
    """Test trying to access a Zmanim attribute that isn't in the class."""
    with pytest.raises(AttributeError):
        z = Zmanim()
        assert z.__getattr__(name) is None  # pylint: disable=unnecessary-dunder-call


def test_attributes_in_dir() -> None:
    """Test that Zmanim attributes are in the dir."""
    keys = {
        "alot_hashachar",
        "netz_hachama",
        "plag_hamincha",
        "shkia",
        "tset_hakohavim",
    }
    assert keys.issubset(set(dir(Zmanim())))


@pytest.mark.parametrize(
    ("language", "name", "prefix"),
    [("en", "Shkia", "Shkia: "), ("he", "שקיעה", "שקיעה: ")],
)
@pytest.mark.parametrize("location", ["New York"], indirect=True)
def test_zman_name_and_description(
    language: Language, name: str, prefix: str, location: Location
) -> None:
    """A Zman stringifies to its translated name and describes its time."""
    set_language(language)
    shkia = Zmanim(date=dt.date(2024, 6, 14), location=location).shkia
    assert str(shkia) == name
    assert shkia.description == f"{prefix}{shkia.local.strftime('%H:%M')}"


@pytest.mark.parametrize("location", ["New York"], indirect=True)
def test_zman_description_no_fallback(
    location: Location, caplog: pytest.LogCaptureFixture
) -> None:
    """Every zman has a dedicated description entry, so there is no fallback."""
    set_language("en")
    zman = Zmanim(date=dt.date(2024, 6, 14), location=location).chatzot_halayla
    with caplog.at_level(logging.ERROR):
        assert str(zman) == "Midnight"
        assert zman.description == f"Halachic midnight: {zman.local.strftime('%H:%M')}"
    assert "not found" not in caplog.text


@pytest.mark.parametrize("now, offset", [(c[0], c[1]) for c in CANDLES_TEST])
@pytest.mark.parametrize("location", ["New York"], indirect=True)
def test_candle_lighting_obj(now: dt.datetime, offset: int, location: Location) -> None:
    """candle_lighting_obj mirrors the candle_lighting datetime as a Zman."""
    set_language("en")
    zmanim = Zmanim(
        date=now.date(),
        location=location,
        candle_lighting_offset=offset,
        havdalah_offset=42,
    )
    obj = zmanim.candle_lighting_obj
    if zmanim.candle_lighting is None:
        assert obj is None
    else:
        assert obj is not None
        assert obj.name == "candle_lighting"
        assert obj.local == zmanim.candle_lighting
        assert str(obj) == "Candle Lighting"


@pytest.mark.parametrize("now, offset", [(h[0], h[1]) for h in HAVDALAH_TEST])
@pytest.mark.parametrize("location", ["New York"], indirect=True)
def test_havdalah_obj(now: dt.datetime, offset: int, location: Location) -> None:
    """havdalah_obj mirrors the havdalah datetime as a Zman."""
    set_language("en")
    zmanim = Zmanim(date=now.date(), location=location, havdalah_offset=offset)
    obj = zmanim.havdalah_obj
    if zmanim.havdalah is None:
        assert obj is None
    else:
        assert obj is not None
        assert obj.name == "havdalah"
        assert obj.local == zmanim.havdalah
        assert str(obj) == "Havdalah"


@pytest.mark.parametrize(
    "kwargs",
    [
        {
            "name": "",
            "measurement_type": MeasurementType.DEGREES,
            "value": 7.083,
            "reference": "shkia",
        },
        {
            "name": "bad_solar",
            "measurement_type": MeasurementType.SOLAR_EVENT,
            "reference": "other",
        },
        {
            "name": "bad_deg_ref",
            "measurement_type": MeasurementType.DEGREES,
            "value": 7.083,
            "reference": "midday",
        },
        {
            "name": "bad_deg_zero",
            "measurement_type": MeasurementType.DEGREES,
            "value": 0.0,
            "reference": "shkia",
        },
        {
            "name": "bad_deg_high",
            "measurement_type": MeasurementType.DEGREES,
            "value": 90.0,
            "reference": "shkia",
        },
        {
            "name": "bad_ref",
            "measurement_type": MeasurementType.FIXED_MINUTES,
            "value": 10.0,
            "reference": "",
        },
    ],
)
def test_zman_base_config_validation(kwargs: dict[str, object]) -> None:
    """Invalid ZmanBaseConfig parameters raise ValueError."""
    with pytest.raises(ValueError):
        ZmanBaseConfig(**kwargs)  # type: ignore[arg-type]


@pytest.mark.parametrize("location", ["New York"], indirect=True)
def test_register_custom_zman_degrees(location: Location) -> None:
    """Registering a 7.083-degree tzeit zman exposes it via dict, attr, and dir."""
    zmanim = Zmanim(date=dt.date(2027, 1, 2), location=location)
    custom = ZmanBaseConfig(
        name="tset_hakohavim_7_083",
        measurement_type=MeasurementType.DEGREES,
        value=7.083,
        reference="sunset",
        description="Nightfall (7.083 deg): {time}",
    )
    zmanim.register_zman(custom)

    assert "tset_hakohavim_7_083" in dir(zmanim)
    tzeit = zmanim.tset_hakohavim_7_083
    assert (
        zmanim.tset_hakohavim_tsom.local
        < tzeit.local
        < zmanim.tset_hakohavim_shabbat.local
    )
    assert (
        tzeit.description == f"Nightfall (7.083 deg): {tzeit.local.strftime('%H:%M')}"
    )


@pytest.mark.parametrize("location", ["New York"], indirect=True)
def test_register_custom_morning_and_chained_zmanim(location: Location) -> None:
    """Support rising degrees, aliases, and chained custom zman references."""
    alot_19_8 = ZmanBaseConfig(
        name="alot_19_8",
        measurement_type=MeasurementType.DEGREES,
        value=19.8,
        reference="sunrise",
        description="Alot 19.8 deg",
    )
    ten_after_alot = ZmanBaseConfig(
        name="after_alot_19_8",
        measurement_type=MeasurementType.FIXED_MINUTES,
        value=10.0,
        reference="alot_19_8",
    )
    zmanim = Zmanim(
        date=dt.date(2027, 1, 2),
        location=location,
        custom_zmanim=(ten_after_alot, alot_19_8),
    )

    assert zmanim.alot_19_8.local < zmanim.alot_hashachar.local
    assert zmanim.alot_19_8.description == "Alot 19.8 deg"
    assert zmanim.after_alot_19_8.local == zmanim.alot_19_8.local + dt.timedelta(
        minutes=10
    )


@pytest.mark.parametrize("location", ["New York"], indirect=True)
def test_register_zman_override_invalidates_cache_and_cascades(
    location: Location,
) -> None:
    """Overriding an existing zman invalidates cache and updates dependents."""
    zmanim = Zmanim(date=dt.date(2027, 1, 2), location=location)
    original_shema_mga = zmanim.sof_zman_shema_mga.local
    original_havdalah = zmanim.havdalah
    assert original_havdalah is not None

    zmanim.register_zman(
        ZmanBaseConfig(
            name="alot_hashachar",
            measurement_type=MeasurementType.FIXED_MINUTES,
            value=-72.0,
            reference="netz_hachama",
        )
    )
    zmanim.register_zman(
        ZmanBaseConfig(
            name="tset_hakohavim_shabbat",
            measurement_type=MeasurementType.DEGREES,
            value=7.083,
            reference="shkia",
        )
    )

    assert zmanim.sof_zman_shema_mga.local != original_shema_mga
    assert zmanim.havdalah is not None
    assert zmanim.havdalah < original_havdalah
    assert zmanim.havdalah == zmanim.tset_hakohavim_shabbat.local


@pytest.mark.parametrize("location", ["New York"], indirect=True)
def test_havdalah_config_degrees_and_yom_tov(location: Location) -> None:
    """havdalah_config drives havdalah, issur_melacha, and 2nd-night Yom Tov candles."""
    cfg_7_083 = ZmanBaseConfig(
        name="havdalah_7_083",
        measurement_type=MeasurementType.DEGREES,
        value=7.083,
        reference="shkia",
    )
    default_shabbat = Zmanim(date=dt.date(2027, 1, 2), location=location)
    custom_shabbat = Zmanim(
        date=dt.date(2027, 1, 2), location=location, havdalah_config=cfg_7_083
    )

    assert default_shabbat.havdalah is not None
    assert custom_shabbat.havdalah is not None
    assert custom_shabbat.havdalah < default_shabbat.havdalah
    # Between 7.083 deg and 8.5 deg, issur melacha has ended for custom_shabbat only.
    midpoint = custom_shabbat.havdalah + dt.timedelta(minutes=1)
    assert not custom_shabbat.issur_melacha_in_effect(midpoint)
    assert custom_shabbat.motzei_shabbat_chag(midpoint)
    assert default_shabbat.issur_melacha_in_effect(midpoint)

    # First day of Rosh Hashanah (2018-09-10):
    # second-night candle lighting uses havdalah time.
    yt_default = Zmanim(date=dt.date(2018, 9, 10), location=location)
    yt_custom = Zmanim(
        date=dt.date(2018, 9, 10), location=location, havdalah_config=cfg_7_083
    )
    assert yt_default.candle_lighting is not None
    assert yt_custom.candle_lighting is not None
    assert yt_custom.candle_lighting < yt_default.candle_lighting


@pytest.mark.parametrize("location", ["New York"], indirect=True)
def test_havdalah_config_fixed_minutes_and_errors(location: Location) -> None:
    """havdalah_config supports fixed minutes and rejects invalid combinations."""
    fixed_cfg = ZmanBaseConfig(
        name="havdalah_42",
        measurement_type=MeasurementType.FIXED_MINUTES,
        value=42.0,
        reference="shkia",
    )
    by_offset = Zmanim(date=dt.date(2027, 1, 2), location=location, havdalah_offset=42)
    by_config = Zmanim(
        date=dt.date(2027, 1, 2), location=location, havdalah_config=fixed_cfg
    )
    assert by_config.havdalah == by_offset.havdalah

    with pytest.raises(ValueError, match="Cannot specify both"):
        Zmanim(
            date=dt.date(2027, 1, 2),
            location=location,
            havdalah_offset=42,
            havdalah_config=fixed_cfg,
        )

    bad_havdalah = ZmanBaseConfig(
        name="bad_havdalah",
        measurement_type=MeasurementType.FIXED_MINUTES,
        value=10.0,
        reference="nonexistent",
    )
    with pytest.raises(ValueError, match="Unknown reference"):
        _ = Zmanim(
            date=dt.date(2027, 1, 2), location=location, havdalah_config=bad_havdalah
        ).havdalah


@pytest.mark.parametrize("location", ["New York"], indirect=True)
def test_register_zman_unresolvable_reference_raises(location: Location) -> None:
    """Cyclic or unknown references in registered zmanim raise ValueError."""
    zmanim = Zmanim(date=dt.date(2027, 1, 2), location=location)
    zmanim.register_zman(
        ZmanBaseConfig(
            name="a",
            measurement_type=MeasurementType.FIXED_MINUTES,
            value=5.0,
            reference="b",
        )
    )
    zmanim.register_zman(
        ZmanBaseConfig(
            name="b",
            measurement_type=MeasurementType.FIXED_MINUTES,
            value=5.0,
            reference="a",
        )
    )
    with pytest.raises(ValueError, match="Unresolvable or cyclic"):
        _ = zmanim.zmanim


@pytest.mark.parametrize("location", ["New York"], indirect=True)
def test_zman_presets_discovery_and_usage(location: Location) -> None:
    """Built-in ZmanPresets can be discovered and applied to Zmanim."""
    all_presets = ZmanPresets.all()
    assert "tzeit_7_083_degrees" in all_presets
    assert "alot_72_minutes" in all_presets

    shabbat_presets = ZmanPresets.for_zman("tset_hakohavim_shabbat")
    assert set(shabbat_presets) >= {
        "tzeit_7_083_degrees",
        "tzeit_8_5_degrees",
        "tzeit_42_minutes",
        "tzeit_72_minutes",
        "tzeit_rabeinu_tam",
    }
    assert all(cfg.name == "tset_hakohavim_shabbat" for cfg in shabbat_presets.values())

    zmanim = Zmanim(
        date=dt.date(2027, 1, 2),
        location=location,
        custom_zmanim=(ZmanPresets.TZEIT_7_083_DEGREES,),
    )
    by_havdalah_cfg = Zmanim(
        date=dt.date(2027, 1, 2),
        location=location,
        havdalah_config=ZmanPresets.TZEIT_7_083_DEGREES,
    )
    assert zmanim.havdalah == by_havdalah_cfg.havdalah
    assert zmanim.tset_hakohavim_shabbat.local == by_havdalah_cfg.havdalah
