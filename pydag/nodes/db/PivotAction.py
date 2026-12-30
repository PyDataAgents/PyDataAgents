from dataclasses import dataclass, field
import pandas as pd


from pydag.utils.DataUtils import DataUtils
from pydag.nodes.Action import Action
from pydag.nodes.BufferNode import BufferNode


@dataclass
class PivotAction(BufferNode, Action):
    """ 
    
    Args:
        BufferNode (_type_): _description_
        Action (_type_): _description_
    """
    
    index : str | list = field(default_factory=list)
    columns : str | list = field(default_factory=list)
    values : str | list = field(default_factory=list)
    aggfunc : str | list = field(default_factory=list)
    
    def _on_execute(self):
        data = self.get_parent_data()
        df : pd.DataFrame = DataUtils.dict_to_dataframe(data)        
        
        if isinstance(self.values, str):
            self.values = [self.values]
        
        pivot = df.pivot_table(
            index=self.index,
            columns=self.columns,
            values=self.values,
            aggfunc=self.aggfunc
        )
        
        # Fill missing values if needed
        #pivot = pivot.fillna(0)
        
        if isinstance(pivot.columns, pd.MultiIndex):
            pivot.columns = [
                "_".join([str(c) for c in col if c != ""])
                for col in pivot.columns
            ]
        result = pivot.reset_index().to_dict(orient="records")
        self.add_data(result)