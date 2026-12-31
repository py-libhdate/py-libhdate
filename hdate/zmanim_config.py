"""Configuration types for Jewish calendrical times (Zmanim)."""

from dataclasses import dataclass
from enum import StrEnum

_REFERENCE_ALIASES: dict[str, str] = {
    "sunrise": "netz_hachama",
    "sunset": "shkia",
    "midday": "chatzot_hayom",
}

_SOLAR_EVENT_REFERENCES = frozenset({"sunrise", "sunset", "midday"})
_DEGREE_REFERENCES = frozenset({"sunrise", "netz_hachama", "sunset", "shkia"})


class MeasurementType(StrEnum):
    """How a zman's offset value is calculated."""

    SOLAR_EVENT = "solar_event"
    DEGREES = "degrees"
    FIXED_MINUTES = "fixed_minutes"
    PROPORTIONAL_HOURS = "proportional_hours"
    PROPORTIONAL_MINUTES = "proportional_minutes"


@dataclass(frozen=True)
class ZmanBaseConfig:
    """Configuration describing how to calculate a single zman."""

    name: str
    measurement_type: MeasurementType
    value: float = 0.0
    reference: str = ""
    description: str | None = None

    def __post_init__(self) -> None:
        if not self.name:
            raise ValueError("Zman config name must be non-empty")
        if self.measurement_type is MeasurementType.SOLAR_EVENT:
            if self.reference not in _SOLAR_EVENT_REFERENCES:
                raise ValueError(
                    f"SOLAR_EVENT reference must be one of "
                    f"{sorted(_SOLAR_EVENT_REFERENCES)}, got {self.reference!r}"
                )
        elif self.measurement_type is MeasurementType.DEGREES:
            if self.reference not in _DEGREE_REFERENCES:
                raise ValueError(
                    f"DEGREES reference must be one of "
                    f"{sorted(_DEGREE_REFERENCES)}, got {self.reference!r}"
                )
            if not 0.0 < self.value < 90.0:
                raise ValueError(
                    f"DEGREES value must be between 0 and 90, got {self.value}"
                )
        elif not self.reference:
            raise ValueError(
                f"{self.measurement_type.value} requires a non-empty reference"
            )

    @property
    def canonical_reference(self) -> str:
        """Return the canonical zman name for the reference anchor."""
        return _REFERENCE_ALIASES.get(self.reference, self.reference)

    @property
    def is_rising(self) -> bool:
        """Return True if a DEGREES zman refers to a morning (rising) transit."""
        return self.reference in ("sunrise", "netz_hachama")


class ZmanPresets:
    """Built-in halachic zmanim calculation presets.

    Each preset is a :class:`ZmanBaseConfig` targeting a standard zman name.
    Pass a preset to :meth:`Zmanim.register_zman`, ``custom_zmanim``, or
    ``havdalah_config`` to override the default calculation for that zman.
    """

    # Alot HaShachar (dawn)
    ALOT_16_1_DEGREES = ZmanBaseConfig(
        name="alot_hashachar",
        measurement_type=MeasurementType.DEGREES,
        value=16.1,
        reference="netz_hachama",
    )
    ALOT_18_DEGREES = ZmanBaseConfig(
        name="alot_hashachar",
        measurement_type=MeasurementType.DEGREES,
        value=18.0,
        reference="netz_hachama",
    )
    ALOT_19_8_DEGREES = ZmanBaseConfig(
        name="alot_hashachar",
        measurement_type=MeasurementType.DEGREES,
        value=19.8,
        reference="netz_hachama",
    )
    ALOT_72_MINUTES = ZmanBaseConfig(
        name="alot_hashachar",
        measurement_type=MeasurementType.FIXED_MINUTES,
        value=-72.0,
        reference="netz_hachama",
    )
    ALOT_90_MINUTES = ZmanBaseConfig(
        name="alot_hashachar",
        measurement_type=MeasurementType.FIXED_MINUTES,
        value=-90.0,
        reference="netz_hachama",
    )

    # Misheyakir (earliest tallit and tefillin)
    MISHEYAKIR_10_2_DEGREES = ZmanBaseConfig(
        name="talit_and_tefillin",
        measurement_type=MeasurementType.DEGREES,
        value=10.2,
        reference="netz_hachama",
    )
    MISHEYAKIR_11_DEGREES = ZmanBaseConfig(
        name="talit_and_tefillin",
        measurement_type=MeasurementType.DEGREES,
        value=11.0,
        reference="netz_hachama",
    )
    MISHEYAKIR_11_5_DEGREES = ZmanBaseConfig(
        name="talit_and_tefillin",
        measurement_type=MeasurementType.DEGREES,
        value=11.5,
        reference="netz_hachama",
    )

    # Tzeit HaKochavim (nightfall / end of fast / end of Shabbat & Yom Tov)
    TZEIT_6_45_DEGREES = ZmanBaseConfig(
        name="tset_hakohavim_tsom",
        measurement_type=MeasurementType.DEGREES,
        value=6.45,
        reference="shkia",
    )
    TZEIT_7_083_DEGREES = ZmanBaseConfig(
        name="tset_hakohavim_shabbat",
        measurement_type=MeasurementType.DEGREES,
        value=7.083,
        reference="shkia",
    )
    TZEIT_8_5_DEGREES = ZmanBaseConfig(
        name="tset_hakohavim_shabbat",
        measurement_type=MeasurementType.DEGREES,
        value=8.5,
        reference="shkia",
    )
    TZEIT_40_MINUTES = ZmanBaseConfig(
        name="tset_hakohavim_shabbat",
        measurement_type=MeasurementType.FIXED_MINUTES,
        value=40.0,
        reference="shkia",
    )
    TZEIT_42_MINUTES = ZmanBaseConfig(
        name="tset_hakohavim_shabbat",
        measurement_type=MeasurementType.FIXED_MINUTES,
        value=42.0,
        reference="shkia",
    )
    TZEIT_50_MINUTES = ZmanBaseConfig(
        name="tset_hakohavim_shabbat",
        measurement_type=MeasurementType.FIXED_MINUTES,
        value=50.0,
        reference="shkia",
    )
    TZEIT_72_MINUTES = ZmanBaseConfig(
        name="tset_hakohavim_shabbat",
        measurement_type=MeasurementType.FIXED_MINUTES,
        value=72.0,
        reference="shkia",
    )
    TZEIT_RABEINU_TAM = ZmanBaseConfig(
        name="tset_hakohavim_shabbat",
        measurement_type=MeasurementType.PROPORTIONAL_HOURS,
        value=1.2,
        reference="shkia",
    )

    @classmethod
    def all(cls) -> dict[str, ZmanBaseConfig]:
        """Return a mapping of all built-in preset identifiers to configs."""
        return {
            key.lower(): value
            for key, value in cls.__dict__.items()
            if isinstance(value, ZmanBaseConfig)
        }

    @classmethod
    def for_zman(cls, zman_name: str) -> dict[str, ZmanBaseConfig]:
        """Return built-in presets that target a given zman name."""
        return {
            key: config for key, config in cls.all().items() if config.name == zman_name
        }


DEFAULT_ZMANIM_CONFIGS: tuple[ZmanBaseConfig, ...] = (
    ZmanPresets.ALOT_16_1_DEGREES,
    ZmanPresets.MISHEYAKIR_11_DEGREES,
    ZmanBaseConfig(
        name="netz_hachama",
        measurement_type=MeasurementType.SOLAR_EVENT,
        reference="sunrise",
    ),
    ZmanBaseConfig(
        name="sof_zman_shema_mga",
        measurement_type=MeasurementType.PROPORTIONAL_HOURS,
        value=3.0,
        reference="alot_hashachar",
    ),
    ZmanBaseConfig(
        name="sof_zman_shema_gra",
        measurement_type=MeasurementType.PROPORTIONAL_HOURS,
        value=3.0,
        reference="netz_hachama",
    ),
    ZmanBaseConfig(
        name="sof_zman_tfilla_mga",
        measurement_type=MeasurementType.PROPORTIONAL_HOURS,
        value=4.0,
        reference="alot_hashachar",
    ),
    ZmanBaseConfig(
        name="sof_zman_tfilla_gra",
        measurement_type=MeasurementType.PROPORTIONAL_HOURS,
        value=4.0,
        reference="netz_hachama",
    ),
    ZmanBaseConfig(
        name="chatzot_hayom",
        measurement_type=MeasurementType.SOLAR_EVENT,
        reference="midday",
    ),
    ZmanBaseConfig(
        name="mincha_gedola",
        measurement_type=MeasurementType.PROPORTIONAL_HOURS,
        value=6.5,
        reference="netz_hachama",
    ),
    ZmanBaseConfig(
        name="mincha_gedola_30min",
        measurement_type=MeasurementType.FIXED_MINUTES,
        value=30.0,
        reference="chatzot_hayom",
    ),
    ZmanBaseConfig(
        name="mincha_ketana",
        measurement_type=MeasurementType.PROPORTIONAL_HOURS,
        value=9.5,
        reference="netz_hachama",
    ),
    ZmanBaseConfig(
        name="plag_hamincha",
        measurement_type=MeasurementType.PROPORTIONAL_HOURS,
        value=-1.25,
        reference="shkia",
    ),
    ZmanBaseConfig(
        name="shkia",
        measurement_type=MeasurementType.SOLAR_EVENT,
        reference="sunset",
    ),
    ZmanPresets.TZEIT_6_45_DEGREES,
    ZmanPresets.TZEIT_8_5_DEGREES,
    ZmanBaseConfig(
        name="tset_hakohavim",
        measurement_type=MeasurementType.PROPORTIONAL_MINUTES,
        value=18.0,
        reference="shkia",
    ),
    ZmanBaseConfig(
        name="tset_hakohavim_rabeinu_tam",
        measurement_type=MeasurementType.PROPORTIONAL_HOURS,
        value=1.2,
        reference="shkia",
    ),
    ZmanBaseConfig(
        name="chatzot_halayla",
        measurement_type=MeasurementType.FIXED_MINUTES,
        value=720.0,
        reference="chatzot_hayom",
    ),
)
