"""Read-only access to the Assetto Corsa Rally shared memory (Windows).

    from acr_shm import Reader

    with Reader() as r:
        for p in r.frames():                    # one item per new physics packet
            print(p.speed_kmh, p.gear, p.pose)

The pages are opened with FILE_MAP_READ only: nothing is ever written to the game.
"""
import ctypes
import time

from . import layout
from .pose import pose_from_contact_points

FILE_MAP_READ = 0x0004


class NotRunning(Exception):
    """The shared memory pages do not exist (the game is not running or is still in the launcher)."""


class _Map:
    def __init__(self, name, size):
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.OpenFileMappingW.restype = wintypes.HANDLE
        k32.OpenFileMappingW.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR)
        k32.MapViewOfFile.restype = ctypes.c_void_p
        k32.MapViewOfFile.argtypes = (wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD,
                                      ctypes.c_size_t)
        k32.UnmapViewOfFile.argtypes = (ctypes.c_void_p,)
        k32.CloseHandle.argtypes = (wintypes.HANDLE,)
        self._k32, self.ptr, self.size = k32, None, size
        self.h = k32.OpenFileMappingW(FILE_MAP_READ, False, name)
        if not self.h:
            raise NotRunning(name)
        self.ptr = k32.MapViewOfFile(self.h, FILE_MAP_READ, 0, 0, size)
        if not self.ptr:
            k32.CloseHandle(self.h)
            self.h = None
            raise NotRunning(name)

    def read(self):
        return ctypes.string_at(self.ptr, self.size)

    def close(self):
        if self.ptr:
            self._k32.UnmapViewOfFile(self.ptr)
            self.ptr = None
        if self.h:
            self._k32.CloseHandle(self.h)
            self.h = None


class Page:
    """A snapshot of one page. Fields are decoded on access: ``page.gas``, ``page["gas"]``.

    A field with one value gives a number (or a string), a field with more values gives a tuple.
    """
    FIELDS = {}
    __slots__ = ("raw", "t")

    def __init__(self, raw, t=0.0):
        self.raw = raw          # bytes of the page
        self.t = t              # time.perf_counter() when the snapshot was taken

    def __getattr__(self, name):
        try:
            off, st, kind, count = self.FIELDS[name]
        except KeyError:
            raise AttributeError(name) from None
        if kind == "s":
            raw = self.raw[off:off + 2 * count].decode("utf-16-le", errors="ignore")
            return raw.split("\x00", 1)[0].strip()
        v = st.unpack_from(self.raw, off)
        return v[0] if count == 1 else v

    __getitem__ = __getattr__

    @classmethod
    def fields(cls):
        return tuple(cls.FIELDS)

    def as_dict(self):
        """All described fields as a plain dict (tuples become lists), e.g. for JSON."""
        d = {}
        for name in self.FIELDS:
            v = getattr(self, name)
            d[name] = list(v) if isinstance(v, tuple) else v
        return d


class Physics(Page):
    """Physics page: car state, updated at the physics rate (about 333 Hz in AC Rally)."""
    FIELDS = layout.PHYSICS
    __slots__ = ()

    @property
    def speed(self):
        """Speed in m/s."""
        return self.speed_kmh / 3.6

    @property
    def gear_name(self):
        """Gear as text: the raw `gear` value is 0 = reverse, 1 = neutral, 2 = first gear."""
        g = self.gear
        return "R" if g <= 0 else "N" if g == 1 else str(g - 1)

    @property
    def pose(self):
        """Pose from the tyre contact points, or None while the wheels are off the ground."""
        return pose_from_contact_points(self.tyre_contact_point)


class Graphics(Page):
    """Graphics page: session and position data, updated at a lower rate than physics."""
    FIELDS = layout.GRAPHICS
    __slots__ = ()

    @property
    def player_position(self):
        """World (x, y, z) of the player's car from the car coordinates table."""
        ids, pid = self.car_id, self.player_car_id
        slot = ids.index(pid) if pid in ids else 0
        c = self.car_coordinates
        return c[3 * slot:3 * slot + 3]


class Static(Page):
    """Static page: car and track names, filled when a stage is loaded."""
    FIELDS = layout.STATIC
    __slots__ = ()


class Reader:
    """Opens the three pages. Raises NotRunning when the game does not publish them.

    prefix   namespace of the mappings; the game uses ``Local\\``
    names    override the mapping names (used by the tests so that they never touch the real pages)
    """

    def __init__(self, prefix="Local\\", names=None):
        n = dict(layout.PAGE_NAMES)
        n.update(names or {})
        self._maps = []
        try:
            self._phys = self._open(prefix + n["physics"], layout.PHYSICS_SIZE)
            self._gfx = self._open(prefix + n["graphics"], layout.GRAPHICS_SIZE)
            self._stat = self._open(prefix + n["static"], layout.STATIC_SIZE)
        except NotRunning:
            self.close()
            raise
        self._last_id = None
        self._last_new = 0.0

    def _open(self, name, size):
        m = _Map(name, size)
        self._maps.append(m)
        return m

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def close(self):
        for m in self._maps:
            m.close()
        self._maps = []

    def _snapshot(self, m):
        """Copy of a page. The game writes without a lock, so read again if the packet id moved."""
        raw = m.read()
        for _ in range(3):
            again = m.read()
            if again[:4] == raw[:4]:
                break
            raw = again
        return raw

    def physics(self):
        """Current physics page, whether or not it changed since the last call."""
        return Physics(self._snapshot(self._phys), time.perf_counter())

    def graphics(self):
        return Graphics(self._snapshot(self._gfx), time.perf_counter())

    def static(self):
        return Static(self._stat.read(), time.perf_counter())

    def poll(self):
        """Physics page if the game produced a new packet since the last poll, otherwise None."""
        p = self.physics()
        pid = p.packet_id
        if pid == self._last_id:
            return None
        self._last_id, self._last_new = pid, p.t
        return p

    def age(self):
        """Seconds since poll() last saw a new packet (large when the game is paused or in a menu)."""
        return time.perf_counter() - self._last_new if self._last_new else float("inf")

    def frames(self, timeout=None, idle=0.0005):
        """Yield every new physics packet. Ends when no packet arrives for `timeout` seconds.

        timeout=None waits forever; packets stop while the game is paused or in a menu.
        """
        last = time.perf_counter()
        while True:
            p = self.poll()
            if p is not None:
                last = p.t
                yield p
            else:
                if timeout is not None and time.perf_counter() - last > timeout:
                    return
                time.sleep(idle)
