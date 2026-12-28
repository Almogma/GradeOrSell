from gradeorsell.core.rate_limit import Limit

FILES_PER_USER = Limit("files-user", 60, 3600)
"""Reading one can take seconds, and everybody shares the server."""
