from __future__ import annotations

from dataclasses import dataclass, field
import enum
import re
from typing import Optional, Union
import sympy as sp
from sympy.physics import units as u
import pandas as pd

from pydag.nodes.documents.ReadExcelTableAction import ReadExcelTableAction
from pydag.utils.FileUtils import FileUtils

"""
Unit handling for the Formula Engine.

Uses sympy.physics.units as the base (no external dependency such as `pint`
is required). Prefixes (k, M, m, ...) are deliberately stored as plain number
factors instead of sympy `Prefix` objects, because they can behave inconsistently
with `convert_to` (the factor is sometimes applied twice). Plain number factors
make conversions robust and easy to understand.
"""


# ---------------------------------------------------------------------------
# Bekannte Einheiten: Name -> sympy-Ausdruck (Zahlenfaktor * Basiseinheit)
# ---------------------------------------------------------------------------
UNIT_TABLE: dict[str, sp.Expr] = {
    # dimensionsless
    "1": sp.Integer(1),
    "-": sp.Integer(1),
    "": sp.Integer(1),
    "dimensionless": sp.Integer(1),
    "rad": sp.Integer(1),  # rad ist dimensionslos (m/m)
    "deg": sp.pi / 180,
    "°": sp.pi / 180,
    "%": sp.Rational(1, 100),
    # length
    "meter": u.meter,
    "m": u.meter,
    "mm": sp.Rational(1, 1000) * u.meter,
    "millimeter": sp.Rational(1, 1000) * u.meter,
    "cm": sp.Rational(1, 100) * u.meter,
    "km": 1000 * u.meter,
    "µm": sp.Rational(1, 1000000) * u.meter,
    # area
    "m**2": u.meter**2,
    "mm**2": sp.Rational(1, 1000) ** 2 * u.meter**2,
    "cm**2": sp.Rational(1, 100) ** 2 * u.meter**2,
    # volume / area moment of inertia
    "m**3": u.meter**3,
    "mm**3": sp.Rational(1, 1000) ** 3 * u.meter**3,
    "cm**3": sp.Rational(1, 100) ** 3 * u.meter**3,
    "m**4": u.meter**4,
    "mm**4": sp.Rational(1, 1000) ** 4 * u.meter**4,
    "cm**4": sp.Rational(1, 100) ** 4 * u.meter**4,
    # Mass
    "kg": u.kilogram,
    "g": sp.Rational(1, 1000) * u.kilogram,
    "t": 1000 * u.kilogram,
    "kg/m**3": u.kilogram / u.meter**3,
    "m**3/s": u.meter**3 / u.second,
    "Pa*s": u.pascal * u.second,
    # Time
    "s": u.second,
    "min": 60 * u.second,
    "h": 3600 * u.second,
    # Force
    "N": u.newton,
    "kN": 1000 * u.newton,
    "MN": 1_000_000 * u.newton,
    # Tension / Pressure
    "Pa": u.pascal,
    "kPa": 1000 * u.pascal,
    "MPa": 1_000_000 * u.pascal,
    "GPa": 1_000_000_000 * u.pascal,
    "N/mm**2": 1_000_000 * u.pascal,  # == MPa
    "kilogram/(meter*second**2)": u.pascal,
    "bar": 100_000 * u.pascal,
    "N/m": u.newton / u.meter,
    "N/mm": 1000 * u.newton / u.meter,
    "N*s/m": u.newton * u.second / u.meter,
    "N*s": u.newton * u.second,
    "kg*m/s": u.kilogram * u.meter / u.second,
    # Moment / Energy / Power
    "N*m": u.newton * u.meter,
    "kN*m": 1000 * u.newton * u.meter,
    "N*mm": sp.Rational(1, 1000) * u.newton * u.meter,
    "J": u.joule,
    "kJ": 1000 * u.joule,
    "W": u.watt,
    "kW": 1000 * u.watt,
    # Speed / Acceleration
    "m/s": u.meter / u.second,
    "km/h": sp.Rational(1, 3.6) * u.meter / u.second,
    "m/s**2": u.meter / u.second**2,
    # Frequency / Rotational Speed
    "Hz": 1 / u.second,
    "1/s": 1 / u.second,
    "1/min": 1 / (60 * u.second),
    "rpm": 1 / (60 * u.second),
    "rad/s": 1 / u.second,
    "rad/s**2": 1 / u.second**2,
    # Temperature (only as Kelvin-Difference)
    "K": u.kelvin,
    "1/K": 1 / u.kelvin,
    "mol": u.mole,
    "J/(mol*K)": u.joule / (u.mole * u.kelvin),
    "J/(kg*K)": u.joule / (u.kilogram * u.kelvin),
    "W/(m*K)": u.watt / (u.meter * u.kelvin),
}

# Bevorzugte Anzeige-Einheit je SI-kohärenter Einheit (aus der Formel-
# Definition selbst, z.B. "Pa" -> zeig lieber "MPa" an).
PREFERRED_DISPLAY: dict[str, str] = {
    "Pa": "MPa",
    "m**4": "mm**4",
    "m**3": "cm**3",
    "m**2": "mm**2",
    "m": "mm",
    "N*m": "N*m",
    "1/s": "1/min",
}

_BASE = [u.meter, u.kilogram, u.second, u.ampere, u.kelvin, u.mole, u.candela]


class UnitError(ValueError):
    pass


def _unit_expr(unit_str: str) -> sp.Expr:
    unit_str = unit_str.strip()
    if unit_str in UNIT_TABLE:
        return UNIT_TABLE[unit_str]
    normalized = unit_str.replace("^", "**").replace(" ", "")
    normalized = re.sub(r"(?<=[a-zA-Z])2\b", "**2", normalized)
    normalized = re.sub(r"(?<=[a-zA-Z])3\b", "**3", normalized)
    normalized = re.sub(r"(?<=[a-zA-Z])4\b", "**4", normalized)
    if normalized in UNIT_TABLE:
        return UNIT_TABLE[normalized]
    raise UnitError(
        f"Unbekannte Einheit '{unit_str}'. Bekannte Einheiten u.a.: "
        f"{', '.join(sorted(k for k in UNIT_TABLE if k and len(k) <= 6))} ..."
    )


def value_to_si(value: float, unit_str: str) -> tuple[float, str]:
    """Wandelt (Zahl, Einheit) in eine reine Zahl in SI-Basiseinheiten um."""
    qty = sp.Float(value) * _unit_expr(unit_str)
    si_expr = u.convert_to(qty, _BASE)
    if si_expr.is_number:
        return float(si_expr), "1"
    coeff, _rest = si_expr.as_coeff_Mul()
    return float(coeff), str(_rest)


def si_to_unit(si_value: float, si_unit_str: str, target_unit: str | None = None) -> tuple[float, str]:
    """
    Converts a numeric value given in the SI-coherent unit
    `si_unit_str` (e.g. "Pa", "N*m", "m**4") to a
    human-friendly target unit. If no explicit target unit is provided,
    PREFERRED_DISPLAY is used; otherwise, the SI unit itself is used.
    """
    if target_unit is None:
        target_unit = PREFERRED_DISPLAY.get(si_unit_str, si_unit_str)
    si_base_expr = _unit_expr(si_unit_str)
    target_expr = _unit_expr(target_unit)
    if si_base_expr.is_number and target_expr.is_number:
        return float(sp.Float(si_value) * si_base_expr / target_expr), target_unit

    # target_expr = prefix_factor * base_unit (z.B. 1e6 * pascal für "MPa").
    # convert_to ignoriert numerische Koeffizienten im Zielausdruck, daher
    # spalten wir den Präfix-Faktor ab und dividieren ihn manuell heraus.
    prefix_factor, base_unit_expr = target_expr.as_coeff_Mul()

    qty = sp.Float(si_value) * si_base_expr
    converted = u.convert_to(qty, base_unit_expr)
    coeff, _rest = converted.as_coeff_Mul()
    try:
        num = float(coeff) / float(prefix_factor)
    except TypeError:
        num = float(coeff.evalf()) / float(prefix_factor)
    return num, target_unit

def known_units() -> list[str]:
    return sorted(k for k in UNIT_TABLE if k)

@dataclass(frozen=True)
class Option:
    name : str | None = field(default=None)
    value : float | None = field(default=None)

@dataclass(frozen=True)
class SymbolMeta:
    """Metadaten zu einer Formelgröße."""
    unit : str  # SI-kohärente Einheit, z.B. "Pa", "N*m", "m**4", "dimensionless"
    options : Optional[list[Option]] | None = field(default=None)
    label_de: Optional[str] | None = field(default=None, kw_only=True)
    description_de: Optional[str] | None = field(default=None, kw_only=True)
    label_en: Optional[str] | None = field(default=None, kw_only=True)
    description_en: Optional[str] | None = field(default=None, kw_only=True)

@dataclass(frozen=True)
class SymbolInput:
    value : int | float | list
    unit : str  # SI-kohärente Einheit, z.B. "Pa", "N*m", "m**4", "dimensionless"

@dataclass
class FormulaSet:
    id : str = field(default=None)
    categories : list[str] = field(default_factory=list)
    name : str = field(default=None)
    formulas : dict[int, Formula] = field(default_factory=dict)
    symbols : dict[str, SymbolMeta] = field(default_factory=dict, metadata={"description": ""})
    sources : list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    label_de: str = field(default=None, kw_only=True)
    description_de: str = field(default=None, kw_only=True)
    label_en: str = field(default=None, kw_only=True)
    description_en: str = field(default=None, kw_only=True)
    lookups : dict[str, Lookup] = field(default_factory=dict, metadata={"description": "lookup datamodel"})

@dataclass
class Formula:
    equation : sp.Eq = None
    label_de: str = field(default=None, kw_only=True)
    description_de: str = field(default=None, kw_only=True)
    label_en: str = field(default=None, kw_only=True)
    description_en: str = field(default=None, kw_only=True)

    def get_symbols(self) -> set[str]:
        return {str(s) for s in self.equation.free_symbols}

    def has_symbol(self, symbol_name : str) -> bool:
        return self.equation.has(sp.symbols(symbol_name))

@dataclass(frozen=True)
class MaterialProperty(SymbolMeta):
    value : float | None = field(default = None, metadata={"description": "default value of the material property"})

@dataclass
class MechanicalProperties():
    E : Optional[MaterialProperty] = MaterialProperty(unit="Pa", description_de="Elastizitätsmodul (E-Modul)", description_en="elastic modulus")
    G : Optional[MaterialProperty] = MaterialProperty(unit="Pa", description_de="Schubmodul (G-Modul)", description_en="shear modulus")
    nu : Optional[MaterialProperty] = MaterialProperty(unit="dimensionless", description_de="Querkontraktionszahl (Poissonzahl)", description_en="poisson's ratio")
    R_p_02 : Optional[MaterialProperty] = MaterialProperty(unit="Pa", description_de="Streckgrenze / 0,2%-Dehngrenze", description_en="yield strength")
    R_m : Optional[MaterialProperty] = MaterialProperty(unit="Pa", description_de="Zugfestigkeit", description_en="tensile strength")
    rho : Optional[MaterialProperty] = MaterialProperty(unit="kg/m**3", description_de="Dichte", description_en="density")
    alpha : Optional[MaterialProperty] = MaterialProperty(unit="1/K", description_de="linearer Wärmeausdehnungskoeffizient", description_en="coefficient of linear thermal expansion")
    c_p : Optional[MaterialProperty] = MaterialProperty(unit="J/(kg*K)", description_de="spezifische Wärmekapazität", description_en="specific heat capacity")
    lambda_th : Optional[MaterialProperty] = MaterialProperty(unit="W/(m*K)", description_de="Wärmeleitfähigkeit", description_en="thermal conductivity")
    A : Optional[MaterialProperty] = MaterialProperty(unit="dimensionless", description_de="Bruchdehnung (bei Zugversuch)", description_en="elongation after fracture")
    H_RC : Optional[MaterialProperty] = MaterialProperty(unit="HRC", description_de="Rockwell C Härte", description_en="rockwell hardness")
    H_V : Optional[MaterialProperty] = MaterialProperty(unit="HV", description_de="Vickers Härte HV10", description_en="vickers hardness")
    H_BW : Optional[MaterialProperty] = MaterialProperty(unit="HBW", description_de="Brinell Härte", description_en="brinell hardness")
    
@dataclass
class ChemicalProperties():
    chemical_composition : dict[str, str] | None = field(default_factory=dict, metadata={"desription": ""})
   
@dataclass
class TechnologicalProperties():
    weldability : str | None = field(default=None)
    heat_treatment : dict[str, str] = field(default_factory=dict)

@dataclass
class Material:
    id : str = None
    name : str = None    
    material_number_DIN_EN_100027_2 : Optional[str] | None = None
    chemical_name_DIN_EN_10027_1 : Optional[str] | None = None
    material_groups : Optional[dict[str, str]] | None = None
    standards : Optional[list[str]] | None = None
    common_names : Optional[list[str]] = None
    mechanical_properties : MechanicalProperties = field(default_factory=MechanicalProperties())
    chemical_properties : ChemicalProperties = field(default_factory=ChemicalProperties())
    technological_properties : TechnologicalProperties = field(default_factory=TechnologicalProperties())
    sources : Optional[list[str]] = None
    note : Optional[str] = None
    tags : Optional[list[str]] = field(default_factory=list)

class LookupSource(str, enum.Enum):
    XLSX = "xlsx"

class LookupReturnType(str, enum.Enum):
    SINGLE = "single"
    LIST = "list"
    DICT = "dict"
    
@dataclass
class Lookup:
    description_de: str = field(default=None, kw_only=True)
    description_en: str = field(default=None, kw_only=True)
    source : str = field(default=None, metadata={"description": ""})
    endpoint : str = field(default=None, metadata={"description": ""})
    target : str = field(default=None, metadata={"description": ""})
    query : str = field(default=None, metadata={"description": ""})
    return_type : str = field(default=LookupReturnType.SINGLE.value, metadata={"description": ""})
    
    def lookup(self, query_inputs : dict[str, Union[str,float]]) -> list | dict | str | int | float:
        df : pd.DataFrame = self._make_dataframe()
        q : str = self.query
        for k, v in query_inputs.items():
            if isinstance(v, str):
                q = q.replace(f"@{k}", f"'{v}")
            elif isinstance(v, float):
                q = q.replace(f"@{k}", f"{v}")
            else:
                raise ValueError("query inputs must be either str or float")
        result : pd.DataFrame = df.query(q)[self.target]
        match self.return_type:
            case LookupReturnType.SINGLE.value:
                return result.iloc[0].item()
            case LookupReturnType.LIST.value:
                return result.tolist()
            case LookupReturnType.DICT.value:
                return result.to_dict()
            
    def get_query_params(self) -> set[str]:
        params = set(re.findall(r"@(\w+)", self.query))
        return params
    
    def _make_dataframe(self) -> pd.DataFrame:
        match self.source:
            case LookupSource.XLSX.value:
                return self._dataframe_from_xlsx()
            case _:
                return None
            
    
    def _dataframe_from_xlsx(self):
        ep : str = self.endpoint        
        fp, sheet, table = re.fullmatch(r"\[(.*?)\](?:(.*?)!)?(.*)", ep).groups()
        if FileUtils.exists_file(fp):
            reta : ReadExcelTableAction
            if sheet:
                reta = ReadExcelTableAction(excel_file=fp, sheet_name=sheet, table_name=table)
            else:
                reta = ReadExcelTableAction(excel_file=fp, table_name=table)
            reta.install()
            reta.execute()
            d = reta.get_data()
            df : pd.DataFrame = pd.DataFrame(d)
            return df
        else:
            return None