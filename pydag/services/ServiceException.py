from pydag.agents.AgentElementException import AgentElementException


class ServiceException(AgentElementException):
    """
    Custom exception class for the `Service` classes.
    
    This exception is raised when there is an error in a `Service`.
    """