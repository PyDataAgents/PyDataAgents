from pydag.services.ServiceException import ServiceException


class DataModelException(ServiceException):
    """
    Custom exception class for the `DataModel` classes.
    
    This exception is raised when there is an error in a DataModel related class.
    """