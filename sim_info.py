"""
Lit la mémoire partagée d'Assetto Corsa.
Le jeu balance ses données physiques dans "Local\\acpmf_physics" (Windows).
On ouvre ça en lecture seule avec mmap et on pioche les champs qu'on veut.
"""
import mmap
import struct


# Nom du bloc mémoire exposé par AC (doc Kunos)
SHARED_MEMORY_NAME = "Local\\acpmf_physics"

# La struct fait ~400 octets, on prend 512 pour avoir un peu de marge
PHYSICS_STRUCT_SIZE = 512

# Position de chaque champ dans le bloc (chaque champ = 4 octets)
# Ordre réel : packetId, gas, brake, fuel, gear, rpms, steerAngle, speedKmh
OFFSET_GEAR = 16        # int
OFFSET_RPM = 20         # int
OFFSET_SPEED_KMH = 28   # float


class SimInfo:
    """Accès aux données live d'Assetto Corsa."""

    def __init__(self):
        self.mem = None
        self.connected = False
        self._connect()

    def _connect(self, silent: bool = False):
        # Si AC tourne pas, mmap lève FileNotFoundError
        try:
            self.mem = mmap.mmap(
                -1, PHYSICS_STRUCT_SIZE, SHARED_MEMORY_NAME, access=mmap.ACCESS_READ
            )
            self.connected = True
            if not silent:
                print("[OK]   Connecté à la mémoire partagée d'Assetto Corsa")
        except (FileNotFoundError, OSError):
            # Pas de jeu lancé ou pas encore sur le circuit
            self.connected = False
            if not silent:
                print("[WARN] Mémoire partagée introuvable.")
                print("       Lancez Assetto Corsa avec une voiture sur circuit.")

    def _read_bytes(self, offset: int) -> bytes:
        # Lit 4 octets à la position demandée
        if not self.connected or not self.mem:
            return b''
        try:
            self.mem.seek(offset)
            return self.mem.read(4)
        except (ValueError, OSError):
            # Le jeu a coupé pendant qu'on lisait, tant pis
            return b''

    def _read_float(self, offset: int) -> float:
        data = self._read_bytes(offset)
        return struct.unpack('f', data)[0] if len(data) == 4 else 0.0

    def _read_int(self, offset: int) -> int:
        data = self._read_bytes(offset)
        return struct.unpack('i', data)[0] if len(data) == 4 else 0

    @property
    def speed(self) -> float:
        # km/h, déjà dans la bonne unité côté AC
        return max(0.0, self._read_float(OFFSET_SPEED_KMH))

    @property
    def rpm(self) -> int:
        return max(0, self._read_int(OFFSET_RPM))

    @property
    def gear(self) -> int:
        # -1 = marche arrière, 0 = neutre, 1+ = vitesses
        return self._read_int(OFFSET_GEAR)

    def get_telemetry_data(self) -> dict:
        # Le dict est balancé tel quel en JSON par le serveur
        return {
            "speed": round(self.speed, 1),
            "rpm": self.rpm,
            "gear": self.gear,
            "connected": self.connected,
        }

    def reconnect(self):
        # Appelé en boucle quand on est pas connecté → silent pour pas spammer
        if self.mem:
            try:
                self.mem.close()
            except (ValueError, OSError):
                pass
            self.mem = None
        self._connect(silent=True)

    def __del__(self):
        # Petit cleanup au cas où
        if self.mem:
            try:
                self.mem.close()
            except (ValueError, OSError):
                pass

