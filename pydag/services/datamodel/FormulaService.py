from dataclasses import dataclass, field
from itertools import product
from typing import Any, Union
from loguru import logger
import sympy as sp

from pydag.agents.Agent import Agent
from pydag.services.Service import Service
from pydag.services.datamodel.FormulaModels import Formula, FormulaSet, Lookup, SymbolInput, known_units, si_to_unit, value_to_si
from pydag.services.datamodel.FormulaRegistry import FormulaRegistry
from pydag.services.datamodel.MaterialRegistry import MaterialRegistry

class FormulaEngine:
    """
    Core engine: solves a registered formula for one or more
    unknown quantities based on given known values
    (including units).
    """
    
    @staticmethod
    def solve(formula_set : FormulaSet, input_values : dict[str, SymbolInput], targets_units : dict[str, str]) -> dict:
        """
        input_values: {"M_b": SymbolInput(value=150, unit="N*m"), "W_b": SymbolInput(value=20, unit="cm**3")}
        targets_units: keys of the target symbols and their required units, e.g., {"sigma": "MPa"}

        returns the target results
        """
        # check if there are SymbolInputs with non-scalar value
        list_symbols : list[str] = []
        list_values : list[list] = []
        si : SymbolInput
        for k, si in input_values.items():
            if isinstance(si.value, list):
                list_symbols.append(k)
                list_values.append(si.value)
        if len(list_symbols) > 0:
            value_tuples = list(product(*list_values))
            copied_input_values = input_values.copy()
            all_targets_values : dict[str, list] = {}
            for k, _ in targets_units.items():
                all_targets_values[k] = []
            for vt in value_tuples:
                v = 0
                for ls in list_symbols:
                    copied_input_values[ls] = SymbolInput(value=vt[v], unit=input_values[ls].unit)                
                    v += 1
                target_values = FormulaEngine._solve(formula_set, copied_input_values, targets_units)
                for k, tv in target_values.items():
                    if k in all_targets_values:
                        all_targets_values[k].append(tv)
            return all_targets_values
        else:
            return FormulaEngine._solve(formula_set, input_values, targets_units)
        
    @staticmethod
    def _solve(formula_set : FormulaSet, input_values : dict[str, SymbolInput], targets_units : dict[str, str]) -> dict:
        """
        solve for scalar SymbolInput
        """
        equations_available : dict[int, Formula] = formula_set.formulas.copy()
        equations_solvable : dict[int, sp.Eq] = {}
        inputs_available : set[str] = set(input_values.keys())
        inputs_used : set[str] = set()
        symbols_computable : set[str] = set()
        targets : set[str] = set(targets_units.keys())
        lookups : dict[str, Lookup] = formula_set.lookups.copy()
        
        # resolve lookups into input_values if possible
        lookup : Lookup
        for k, lookup in lookups.items():
            params : set = lookup.get_query_params()
            if len(params - inputs_available) == 0:
                qi : dict[str, Union[str,float]] = {}
                for p in params:
                    qi[p] = input_values[p].value
                r = lookup.lookup(qi)
                si = SymbolInput(r, formula_set.symbols[k].unit)
                input_values[k] = si
                inputs_available.add(k)
        
        n_c : int = len(symbols_computable)
        n_c_last : int = -1
        
        while n_c > n_c_last:
            indices_used : set[int] = set()
            for i, formula in equations_available.items():
                formula_symbols : set[str] = formula.get_symbols()
                remaining_symbols : set[str] = formula_symbols - inputs_available - symbols_computable
                if len(remaining_symbols) == 1:
                    symbols_computable = symbols_computable | remaining_symbols
                    equations_solvable[i] = formula.equation
                    indices_used.add(i)
                    inputs_used = (formula_symbols & inputs_available) | inputs_used
            for i in indices_used:
                equations_available.pop(i, None)
            n_c_last = n_c
            n_c = len(symbols_computable)
            if len(targets - symbols_computable - inputs_used) == 0:
                n_c = 0
                break
        
        if len(targets - symbols_computable - inputs_used) > 0:
            logger.error("Not all targets are included in computable symbols")
            return {}
        
        if len(equations_solvable) == len(symbols_computable):
            # assemble correct input values
            symbol_inputs : dict[sp.Symbol, float] = {}            
            used_inputs : dict[str, SymbolInput] = {k: v for k, v in input_values.items() if k in inputs_used}
            for symbol_name, symbol_input in used_inputs.items():
                input_unit = symbol_input.unit
                input_value = symbol_input.value
                formula_unit = formula_set.symbols[symbol_name].unit
                if formula_unit != input_unit:
                    si_value, si_unit = value_to_si(input_value, input_unit)
                    formula_value, tu = si_to_unit(si_value, si_unit, formula_unit)
                else:
                    formula_value = input_value
                symbol = sp.symbols(symbol_name)
                symbol_inputs[symbol] = formula_value
            substituted_equations : list[sp.Eq] = [eq.subs(symbol_inputs) for eq in equations_solvable.values()]
            target_symbols : list[sp.Symbol] = [sp.symbols(target) for target in symbols_computable]
            solution : dict = sp.solve(substituted_equations, target_symbols, dict=True)
            if len(solution) > 0:
                if len(solution[0]) > 0:
                    target_values : dict = {}                        
                    for symbol_name, target_unit in targets_units.items():
                        symbol = sp.symbols(symbol_name)
                        if symbol in solution[0]:
                            formula_value = solution[0][symbol]
                            formula_unit = formula_set.symbols[symbol_name].unit
                            if formula_unit != target_unit:
                                si_value, si_unit = value_to_si(float(formula_value), formula_unit)
                                target_value, tu = si_to_unit(si_value, si_unit, target_unit)
                            else:
                                target_value = float(formula_value)
                            target_values[symbol_name] = {"value": target_value, "unit": target_unit}
                    # resolve lookups if required for targets
                    target_lookups = targets & set(lookups.keys())
                    if len(target_lookups) > 0:
                        for tl in target_lookups:
                            params : set = lookups[tl].get_query_params()
                            if len(params - inputs_available - set(solution[0].keys())) == 0:
                                qi : dict[str, Union[str,float]] = {}
                                for p in params:
                                    if p in input_values:
                                        qi[p] = input_values[p].value
                                    elif p in solution[0]:
                                        qi[p] = solution[0][p]                                    
                                r = lookup.lookup(qi)
                                target_values[tl] = {"value": r, "unit": targets_units[tl]}
                    return target_values
                else:
                    logger.error("System of equations could not be solved")
                    return {}
            else:
                logger.error("System of equations could not be solved")
                return {}
        else: 
            logger.error("Number of equations to solve does not equal number of unknwon symbols to solve for")     
            return {}



@dataclass
class FormulaService(Service):
    """ 
    A `Service` that provides access to a library of engineering formulas and materials. It allows users to list available formula categories, search for formulas, retrieve detailed information about specific formulas, and solve formulas given known values and desired target units. The service also provides a list of supported units for calculations.
    """
    
    formula_registry : FormulaRegistry = field(default=None)
    material_registry : MaterialRegistry = field(default=None)
    
    def __post_init__(self):
        super().__post_init__()
        
    def _on_install(self, agent : Agent = None):
        super()._on_install(agent)
        if self.formula_registry:
            self.formula_registry.install(agent)
        if self.material_registry:
            self.material_registry.install(agent)

    def _on_start(self):
        return
    
    def _on_stop(self):
        return
    
    def list_categories(self) -> list[str]:
        """
        lists all available formula categories (e.g., 'Festigkeitslehre.Biegung').
        Useful to get an overview of the library structure before searching.
        """
        return self.formula_registry.categories()

    def search_formulas(self, query: str = "", category: str | None = None) -> list[dict]:
        """
        searches the formula library per full-text search over name, description,
        tags and quantities. Returns a brief overview (id, name, category, equation,
        variables) — for details call get_formula(id) afterwards.

        Args:
            query: search term, e.g., "biegung", "knicken", "federrate". Empty

                String returns all formulas (possibly filtered by category).
            category: Optional category filter (prefix match), e.g.,
                "Festigkeitslehre" or "Festigkeitslehre.Biegung".
        """
        results : list[FormulaSet] = self.formula_registry.search(query, category)
        return [f.summary() for f in results]

    def get_formula(self, formula_id: str) -> dict:
        """
        returns the complete details of a formula: equation, all symbols
        with unit and description, related formulas, validity range and
        source. Always call before solve_formula to know the exact symbol names
        and expected units.

        Args:
            formula_id: The ID of the formula, e.g., "biegespannung".
        """
        try:
            f = self.formula_registry.formula(formula_id)
        except KeyError as e:
            return {"error": str(e)}
        return f.detail()

    def solve_formula(self, formula_id: str, known_values: dict[str, Any], target_units: dict[str, str] | None = None) -> dict:
        """
        solves a formula symbolically for the missing variable(s) and calculates the numeric result including unit conversion.

        Provide all known quantities (Name -> {"value": number, "unit": unit}),
        omit exactly the sought-after variable(s). Call get_formula beforehand
        to see the exact symbol names and plausible units.

        Args:
            formula_id: Die ID der Formel, z.B. "biegespannung".
            known_values: z.B. {"M_b": {"value": 150, "unit": "N*m"},
                                "W_b": {"value": 20, "unit": "cm**3"}}
            target_units: Optional target-units for the output, e.g.
                {"sigma_b": "MPa"}. Without specification, a sensible
                default unit will be chosen.

        Returns:
            dict with the solved variables and their values, the symbolic calculation path,
            validity conditions and source information. In case of errors (unknown
            quantity, wrong unit, etc.) the response contains an "error" field
            instead of "results".
        """
        try:
            f = self.formula_registry.formula(formula_id)
        except KeyError as e:
            return {"error": str(e)}

        return FormulaEngine.solve(f, known_values, target_units)

    def list_supported_units(self) -> list[str]:
        """
        lists all unit strings that solve_formula accepts for 'unit' fields
        (e.g., "MPa", "kN", "mm**4", "rpm").
        """
        return known_units()