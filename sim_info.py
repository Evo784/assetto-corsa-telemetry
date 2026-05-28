"""Lit la mémoire partagée d'Assetto Corsa."""
import mmap
import struct


SHARED_MEMORY_NAME = "Local\\acpmf_physics"
PHYSICS_STRUCT_SIZE = 512

# Position des champs dans la struct (4 octets chacun)
OFFSET_GEAR = 16
OFFSET_RPM = 20
OFFSET_SPEED_KMH = 28


class SimInfo:
    def __init__(self):
        self.mem = None
        self.connected = False
        self._connect()

    def _connect(self, silent: bool = False):
        try:
            self.mem = mmap.mmap(
                -1, PHYSICS_STRUCT_SIZE, SHARED_MEMORY_NAME, access=mmap.ACCESS_READ
            )
            self.connected = True
            if not silent:
                print("[OK]   Connecté à la mémoire partagée d'Assetto Corsa")
        except (FileNotFoundError, OSError):
            # AC pas lancé
            self.connected = False
            if not silent:
                print("[WARN] Mémoire partagée introuvable.")
                print("       Lancez Assetto Corsa avec une voiture sur circuit.")

    def _read_bytes(self, offset: int) -> bytes:
        if not self.connected or not self.mem:
            return b''
        try:
            self.mem.seek(offset)
            return self.mem.read(4)
        except (ValueError, OSError):
            return b''

    def _read_float(self, offset: int) -> float:
        data = self._read_bytes(offset)
        return struct.unpack('f', data)[0] if len(data) == 4 else 0.0

    def _read_int(self, offset: int) -> int:
        data = self._read_bytes(offset)
        return struct.unpack('i', data)[0] if len(data) == 4 else 0

    @property
    def speed(self) -> float:
        return max(0.0, self._read_float(OFFSET_SPEED_KMH))

    @property
    def rpm(self) -> int:
        return max(0, self._read_int(OFFSET_RPM))

    @property
    def gear(self) -> int:
        # -1 = R, 0 = N, 1+ = vitesses
        return self._read_int(OFFSET_GEAR)

    def get_telemetry_data(self) -> dict:
        return {
            "speed": round(self.speed, 1),
            "rpm": self.rpm,
            "gear": self.gear,
            "connected": self.connected,
        }

    def reconnect(self):
        if self.mem:
            try:
                self.mem.close()
            except (ValueError, OSError):
                pass
            self.mem = None
        self._connect(silent=True)

    def __del__(self):
        if self.mem:
            try:
                self.mem.close()
            except (ValueError, OSError):
                pass

