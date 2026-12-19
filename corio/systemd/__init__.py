# Resolve the optional dependency at the extra boundary for Corio's import hook.
import pystemd as _pystemd

from corio.systemd.job import JobError
from corio.systemd.service import Service, State, services
