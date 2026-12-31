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


DEFAULT_ZMANIM_CONFIGS: tuple[ZmanBaseConfig, ...] = (
    ZmanBaseConfig(
        name="alot_hashachar",
        measurement_type=MeasurementType.DEGREES,
        value=16.1,
        reference="netz_hachama",
    ),
    ZmanBaseConfig(
        name="talit_and_tefillin",
        measurement_type=MeasurementType.DEGREES,
        value=11.0,
        reference="netz_hachama",
    ),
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
    ZmanBaseConfig(
        name="tset_hakohavim_tsom",
        measurement_type=MeasurementType.DEGREES,
        value=6.45,
        reference="shkia",
    ),
    ZmanBaseConfig(
        name="tset_hakohavim_shabbat",
        measurement_type=MeasurementType.DEGREES,
        value=8.5,
        reference="shkia",
    ),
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
