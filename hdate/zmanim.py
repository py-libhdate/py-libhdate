"""
Jewish calendrical times for a given location.

HDate calculates and generates a representation either in English or Hebrew
of the Jewish calendrical times for a given location
"""

import datetime as dt
import logging
import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from functools import cached_property
from typing import cast

from hdate.hebrew_date import is_shabbat
from hdate.holidays import is_yom_tov
from hdate.location import Location
from hdate.translator import TranslatorMixin
from hdate.zmanim_config import (
    DEFAULT_ZMANIM_CONFIGS,
    MeasurementType,
    ZmanBaseConfig,
)

try:
    import astral
    import astral.sun

    _USE_ASTRAL = True
except ImportError:
    _USE_ASTRAL = False

_LOGGER = logging.getLogger(__name__)


@dataclass
class Zman(TranslatorMixin):
    """A specific time."""

    name: str
    minutes: float
    date: dt.date
    timezone: dt.tzinfo
    custom_description: str | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        basetime = dt.datetime.combine(self.date, dt.time()).replace(
            tzinfo=dt.timezone.utc
        )
        # Rounded to the second: proportional hours make fractional minutes.
        self.utc = basetime + dt.timedelta(seconds=round(self.minutes * 60))
        self.local = self.utc.astimezone(self.timezone)

    @property
    def description(self) -> str:
        """Return a description of this time, including the local time of day."""
        template = (
            self.custom_description
            if self.custom_description is not None
            else self.get_translation(f"{self.name}_description")
        )
        return template.format(time=self.local.strftime("%H:%M"))


@dataclass
class Zmanim(TranslatorMixin):  # pylint: disable=too-many-instance-attributes
    """Return Jewish day times.

    The Zmanim class returns times for the specified day ONLY. If you wish to
    obtain times for the interval of a multi-day holiday for example, you need
    to use Zmanim in conjunction with some of the iterative properties of
    HDate. Also, Zmanim are reported regardless of the current time. So the
    havdalah value is constant if the current time is before or after it.
    The current time is only used to report the "issur_melacha_in_effect"
    property.
    """

    date: dt.date = field(default_factory=dt.date.today)
    location: Location = field(default_factory=Location)
    candle_lighting_offset: int = 18
    havdalah_offset: int = 0
    havdalah_config: ZmanBaseConfig | None = None
    custom_zmanim: Sequence[ZmanBaseConfig] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.date, dt.date):
            raise TypeError("date has to be of type datetime.date")
        if self.havdalah_config is not None and self.havdalah_offset != 0:
            raise ValueError("Cannot specify both havdalah_offset and havdalah_config")
        tomorrow = self.date + dt.timedelta(days=1)
        self._today_is_shabbat = is_shabbat(self.date)
        self._tomorrow_is_shabbat = is_shabbat(tomorrow)
        self._today_is_yom_tov = is_yom_tov(self.date, self.location.diaspora)
        self._tomorrow_is_yom_tov = is_yom_tov(tomorrow, self.location.diaspora)
        self._zman_configs: dict[str, ZmanBaseConfig] = {
            cfg.name: cfg for cfg in DEFAULT_ZMANIM_CONFIGS
        }
        for cfg in self.custom_zmanim:
            self.register_zman(cfg)

    def register_zman(self, config: ZmanBaseConfig) -> None:
        """Register a new zman configuration or override an existing one."""
        self._zman_configs[config.name] = config
        self.__dict__.pop("zmanim", None)

    def __str__(self) -> str:
        return "\n".join(
            [f"{zman} - {zman.local.time()}" for _, zman in self.zmanim.items()]
        )

    def __getattr__(self, name: str) -> Zman:
        if name in (zmanim := self.zmanim):
            return zmanim[name]
        raise AttributeError(f"{type(self).__name__} has no attribute {name}")

    def __dir__(self) -> list[str]:
        return [*super().__dir__(), *self.zmanim.keys()]

    def _make_zman(
        self, name: str, minutes: float, custom_description: str | None = None
    ) -> Zman:
        """Build a Zman for the given name and minutes-from-midnight offset."""
        timezone = cast(dt.tzinfo, self.location.timezone)
        return Zman(name, minutes, self.date, timezone, custom_description)

    @property
    def candle_lighting_obj(self) -> Zman | None:
        """Return candle lighting as a Zman, or None if not applicable."""
        # If today is a Yom Tov or Shabbat, and tomorrow is a Yom Tov (that
        # isn't Shabbat) return the havdalah time as the candle lighting time.
        # On a Friday that is Yom Tov, Shabbat candles are still lit before
        # sunset, even if Shabbat is also Yom Tov.
        if (
            (self._today_is_yom_tov or self._today_is_shabbat)
            and self._tomorrow_is_yom_tov
            and not self._tomorrow_is_shabbat
        ):
            return self._make_zman("candle_lighting", self._havdalah_minutes)

        # Otherwise, if today is Friday or erev Yom Tov, return candle
        # lighting.
        if self._tomorrow_is_shabbat or self._tomorrow_is_yom_tov:
            return self._make_zman(
                "candle_lighting", self.shkia.minutes - self.candle_lighting_offset
            )
        return None

    @property
    def candle_lighting(self) -> dt.datetime | None:
        """Return the time for candle lighting, or None if not applicable."""
        obj = self.candle_lighting_obj
        return obj.local if obj is not None else None

    @property
    def _havdalah_minutes(self) -> float:
        """Compute the havdalah minutes-from-midnight offset based on settings."""
        if self.havdalah_config is not None:
            resolved = {key: zman.minutes for key, zman in self.zmanim.items()}
            return self._compute_config_minutes(self.havdalah_config, resolved)
        if self.havdalah_offset == 0:
            return self.tset_hakohavim_shabbat.minutes
        # Otherwise, use the offset.
        return self.shkia.minutes + self.havdalah_offset

    @property
    def havdalah_obj(self) -> Zman | None:
        """Return havdalah as a Zman, or None if not applicable.

        If havdalah_offset is 0, uses the time for three_stars. Otherwise,
        adds the offset to the time of sunset and uses that.
        If it's currently a multi-day YomTov, and the end of the stretch is
        after today, the havdalah value is defined to be None (to avoid
        misleading the user that melacha is permitted).
        """
        # If today is Yom Tov or Shabbat, and tomorrow is Yom Tov or Shabbat,
        # then there is no havdalah value for today. Technically, there is
        # havdalah mikodesh l'kodesh, but that is represented in the
        # candle_lighting value to avoid misuse of the havdalah API.
        if self._today_is_shabbat or self._today_is_yom_tov:
            if self._tomorrow_is_shabbat or self._tomorrow_is_yom_tov:
                return None
            return self._make_zman("havdalah", self._havdalah_minutes)
        return None

    @property
    def havdalah(self) -> dt.datetime | None:
        """Return the time for havdalah, or None if not applicable."""
        obj = self.havdalah_obj
        return obj.local if obj is not None else None

    def _timezone_aware(self, time: dt.datetime) -> dt.datetime:
        """Check if time is tz-naive and make it timezone-aware"""
        if time.tzinfo is None or time.tzinfo.utcoffset(time) is None:
            time = time.replace(tzinfo=cast(dt.tzinfo, self.location.timezone))
        return time

    def issur_melacha_in_effect(self, time: dt.datetime) -> bool:
        """At the given time, return whether issur melacha is in effect."""
        _time = self._timezone_aware(time)
        if (self._today_is_shabbat or self._today_is_yom_tov) and (
            self._tomorrow_is_shabbat or self._tomorrow_is_yom_tov
        ):
            return True
        if (
            (self._today_is_shabbat or self._today_is_yom_tov)
            and self.havdalah is not None
            and (_time < self.havdalah)
        ):
            return True
        if (
            (self._tomorrow_is_shabbat or self._tomorrow_is_yom_tov)
            and self.candle_lighting is not None
            and (_time >= self.candle_lighting)
        ):
            return True

        return False

    def erev_shabbat_chag(self, time: dt.datetime) -> bool:
        """At the given time, return whether erev shabbat or chag"""
        _time = self._timezone_aware(time)
        if self.candle_lighting is None:  # No need to check further
            return False

        if (
            (self._tomorrow_is_shabbat or self._tomorrow_is_yom_tov)
            and (not self._today_is_shabbat and not self._today_is_yom_tov)
            and (_time < self.candle_lighting)
        ):
            return True

        return False

    def motzei_shabbat_chag(self, time: dt.datetime) -> bool:
        """At the given time, return whether motzei shabbat or chag"""
        _time = self._timezone_aware(time)
        if self.havdalah is None:  # If there's no havdala, no need to check further
            return False

        if (self._today_is_shabbat or self._today_is_yom_tov) and (
            _time >= self.havdalah
        ):
            return True

        return False

    def _get_utc_sun_time_deg(self, deg: float) -> tuple[int, int]:
        """Return UTC minute offsets for a sun altitude on the local date."""
        sunrise, sunset = self._calculate_utc_sun_time_deg(deg, self.date)
        if (sunrise, sunset) == (-720, -720):
            return sunrise, sunset

        local_sunrise = (
            dt.datetime.combine(self.date, dt.time.min, tzinfo=dt.timezone.utc)
            + dt.timedelta(minutes=sunrise)
        ).astimezone(cast(dt.tzinfo, self.location.timezone))
        if local_sunrise.date() != self.date:
            adjusted_date = self.date + (self.date - local_sunrise.date())
            sunrise, sunset = self._calculate_utc_sun_time_deg(deg, adjusted_date)
            day_offset = (adjusted_date - self.date).days * 1440
            return sunrise + day_offset, sunset + day_offset
        return sunrise, sunset

    def _calculate_utc_sun_time_deg(
        self, deg: float, calculation_date: dt.date
    ) -> tuple[int, int]:
        """Calculate UTC sun times with NOAA's low-accuracy equations."""

        sunrise_angle = math.radians(deg)  # sun angle at sunrise/set
        day_of_year = float(
            (calculation_date - dt.date(calculation_date.year, 1, 1)).days
        )

        # get radians of sun orbit around earth =)
        # (NOAA's formula uses day_of_year - 1 for a 1-based day; ours is 0-based.)
        gama = 2.0 * math.pi * (day_of_year / 365.0)

        # get the diff betwen suns clock and wall clock in minutes
        eqtime = 229.18 * (
            0.000075
            + 0.001868 * math.cos(gama)
            - 0.032077 * math.sin(gama)
            - 0.014615 * math.cos(2.0 * gama)
            - 0.040849 * math.sin(2.0 * gama)
        )

        # calculate suns declanation at the equater in radians
        decl = (
            0.006918
            - 0.399912 * math.cos(gama)
            + 0.070257 * math.sin(gama)
            - 0.006758 * math.cos(2.0 * gama)
            + 0.000907 * math.sin(2.0 * gama)
            - 0.002697 * math.cos(3.0 * gama)
            + 0.00148 * math.sin(3.0 * gama)
        )

        latitude = math.radians(self.location.latitude)

        # the sun real time diff from noon at sunset/rise in radians
        try:
            hour_angle = math.acos(
                math.cos(sunrise_angle) / (math.cos(latitude) * math.cos(decl))
                - math.tan(latitude) * math.tan(decl)
            )
        # check for too high altitudes and return negative values
        except ValueError:
            return -720, -720

        # we use minutes, ratio is 1440min/2pi
        hour_angle = 720.0 * hour_angle / math.pi

        # get sunset/rise times in utc wall clock in minutes from 00:00 time
        # sunrise / sunset
        longitude = self.location.longitude
        return (
            int(720.0 - 4.0 * longitude - hour_angle - eqtime),
            int(720.0 - 4.0 * longitude + hour_angle - eqtime),
        )

    def _datetime_to_minutes_offset(self, time: dt.datetime) -> int:
        """Return minutes offset from self.date at 00:00."""
        anchor = dt.datetime.combine(self.date, dt.time.min, tzinfo=time.tzinfo)
        delta_seconds = (time - anchor).total_seconds()
        return int(delta_seconds / 60 + 0.5)

    def _get_utc_time_of_transit(self, zenith: float, rising: bool) -> int:
        """Return the time in minutes from 00:00 (utc) for a given sun altitude."""
        astral_observer = astral.Observer(
            latitude=self.location.latitude,
            longitude=self.location.longitude,
            elevation=self.location.altitude or 0.0,
        )
        direction = (
            astral.SunDirection.RISING if rising else astral.SunDirection.SETTING
        )
        timezone = cast(dt.tzinfo, self.location.timezone)
        # Astral works on UTC days. Far east of UTC, a morning event of the local
        # date happens on the previous UTC day (and far west, an evening event on
        # the next one), so retry with the UTC day that gives the local date.
        day = self.date
        time = astral.sun.time_of_transit(astral_observer, day, zenith, direction)
        local_date = time.astimezone(timezone).date()
        if local_date != self.date:
            day += self.date - local_date
            time = astral.sun.time_of_transit(astral_observer, day, zenith, direction)
        return self._datetime_to_minutes_offset(time)

    def _get_transit_or_legacy(
        self, astral_zenith: float, legacy_deg: float, rising: bool
    ) -> int:
        """Return a sun-transit time in minutes from 00:00 (utc).

        Astral is tried first; if the sun never reaches the requested
        altitude, fall back to the legacy calculation. This happens in
        polar day/night, and also for first light on summer nights at high
        latitudes, where the sun never dips far enough below the horizon.
        """
        try:
            return self._get_utc_time_of_transit(astral_zenith, rising)
        except ValueError:
            return self._get_utc_sun_time_deg(legacy_deg)[0 if rising else 1]

    def _get_sun_transit(self, zenith: float, rising: bool) -> float:
        """Return UTC minutes offset for a solar zenith angle."""
        if _USE_ASTRAL:
            return self._get_transit_or_legacy(zenith, zenith, rising)
        return self._get_utc_sun_time_deg(zenith)[0 if rising else 1]

    def _compute_solar_anchors(self) -> tuple[float, float, float]:
        """Compute sunrise, sunset, and midday in UTC minutes."""
        if _USE_ASTRAL:
            sunrise = float(
                self._get_transit_or_legacy(
                    90.0 + astral.sun.SUN_APPARENT_RADIUS, 90.833, True
                )
            )
            sunset = float(
                self._get_transit_or_legacy(
                    90.0 + astral.sun.SUN_APPARENT_RADIUS, 90.833, False
                )
            )
        else:
            raw_sunrise, raw_sunset = self._get_utc_sun_time_deg(90.833)
            sunrise, sunset = float(raw_sunrise), float(raw_sunset)
        midday = (sunset + sunrise) / 2.0
        return sunrise, sunset, midday

    def _compute_config_minutes(
        self,
        config: ZmanBaseConfig,
        resolved: dict[str, float],
        anchors: tuple[float, float, float] | None = None,
    ) -> float:
        """Compute UTC minutes for a single ZmanBaseConfig given resolved times."""
        if anchors is None:
            sunrise = resolved["netz_hachama"]
            sunset = resolved["shkia"]
            midday = resolved["chatzot_hayom"]
        else:
            sunrise, sunset, midday = anchors

        if config.measurement_type is MeasurementType.SOLAR_EVENT:
            anchor_map = {
                "sunrise": sunrise,
                "sunset": sunset,
                "midday": midday,
            }
            return anchor_map[config.reference]

        if config.measurement_type is MeasurementType.DEGREES:
            return self._get_sun_transit(90.0 + config.value, config.is_rising)

        ref = config.canonical_reference
        if ref not in resolved:
            raise ValueError(
                f"Unknown reference {config.reference!r} for zman {config.name!r}"
            )

        if config.measurement_type is MeasurementType.FIXED_MINUTES:
            return resolved[ref] + config.value

        if ref == "alot_hashachar":
            sun_hour = (midday - resolved["alot_hashachar"]) / 6.0
        else:
            sun_hour = (sunset - sunrise) / 12.0

        if config.measurement_type is MeasurementType.PROPORTIONAL_HOURS:
            return resolved[ref] + config.value * sun_hour

        return resolved[ref] + config.value * sun_hour / 60.0

    @cached_property
    def zmanim(self) -> dict[str, Zman]:
        """Return a dict of Jewish times for the given location."""
        anchors = self._compute_solar_anchors()
        resolved: dict[str, float] = {}
        pending = list(self._zman_configs.values())

        while pending:
            next_pending: list[ZmanBaseConfig] = []
            progressed = False
            for config in pending:
                if config.measurement_type in (
                    MeasurementType.SOLAR_EVENT,
                    MeasurementType.DEGREES,
                ):
                    resolved[config.name] = self._compute_config_minutes(
                        config, resolved, anchors
                    )
                    progressed = True
                elif config.canonical_reference in resolved:
                    resolved[config.name] = self._compute_config_minutes(
                        config, resolved, anchors
                    )
                    progressed = True
                else:
                    next_pending.append(config)

            if not progressed:
                unresolved = ", ".join(cfg.name for cfg in next_pending)
                raise ValueError(
                    f"Unresolvable or cyclic zman references: {unresolved}"
                )
            pending = next_pending

        return {
            name: self._make_zman(name, resolved[name], config.description)
            for name, config in self._zman_configs.items()
        }
