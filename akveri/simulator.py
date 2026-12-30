"""Esittelytila: Teslan ajoakun fysikaalinen malli.

Simulaattori tuottaa samat CAN-kehykset kuin auto, joten koko ohjelmaa voi
kokeilla ja esitellä ilman autoa. Aikaa voi nopeuttaa, jolloin
kapasiteettimittaus valmistuu minuuteissa.
"""
from __future__ import annotations

import random
import time

from . import profiles, vin as vinmod
from .bits import encode, put_bits
from .decoder import (ID_BRICKS, ID_ENERGY, ID_HV, ID_LIFETIME, ID_MINMAX, ID_ODO,
                      ID_PACKCFG, ID_SOC, ID_TAXI, ID_VIN, MILE_KM, SX_BATT_ODO, SX_BRICKS,
                      SX_ENERGY, SX_HV, SX_ODO, SX_SOC, SX_VIN)
from .sources import Source


def _vin_with_check(base: str) -> str:
    for c in "0123456789X":
        v = base[:8] + c + base[9:]
        if vinmod.check_digit_ok(v):
            return v
    return base


ESITTELYAUTOT = {
    "m3-lr": {"nimi": "Model 3 Long Range 2020 (NCA)", "opts": {}},
    "m3-lfp": {"nimi": "Model 3 Standard Range Plus 2020, Shanghai (LFP)",
               "opts": {"chem": "LFP", "cells": 106, "nfp_kwh": 52.0, "bol_kwh": 55.0, "weak_cell": 61,
                        "vin": "LRW3E7FA0LC123456"}},
    "m3-nmc": {"nimi": "Model 3 Long Range 2022, Shanghai (NMC)",
               "opts": {"chem": "NMC", "nfp_kwh": 74.6, "bol_kwh": 78.8, "weak_cell": 71,
                        "vin": "LRW3E7EB0NC123456"}},
    "my-lr": {"nimi": "Model Y Long Range 2022, Berliini (NMC)",
              "opts": {"chem": "NMC", "nfp_kwh": 75.1, "bol_kwh": 78.8, "vin": "XP7YGCEK0NB123456"}},
    "ms-85": {"nimi": "Model S 85 2015 (NCA, vanha viestiarkkitehtuuri)",
              "opts": {"platform": "sx", "nfp_kwh": 74.2, "bol_kwh": 81.5, "energy_format": "sx10",
                       "vin": "5YJSA1E20FF123456"}},
    "kona-64": {"nimi": "Hyundai Kona Electric 64 kWh 2020 (NMC)", "malli_id": "hy-kona-64",
                "opts": {"chem": "NMC", "cells": 98, "nfp_kwh": 60.2, "bol_kwh": 64.0, "weak_cell": 40,
                         "vin": "KMHK581GFLU123456"}},
    "ioniq-28": {"nimi": "Hyundai Ioniq Electric 28 kWh 2018 (NMC)", "malli_id": "hy-ioniq-28",
                 "opts": {"chem": "NMC", "cells": 96, "nfp_kwh": 25.9, "bol_kwh": 28.0, "weak_cell": 12,
                          "vin": "KMHC851HFJU123456"}},
    "ioniq-38": {"nimi": "Hyundai Ioniq Electric 38,3 kWh 2020 (NMC)", "malli_id": "hy-ioniq-38",
                 "opts": {"chem": "NMC", "cells": 88, "nfp_kwh": 34.5, "bol_kwh": 38.3, "weak_cell": 30,
                          "bms_soh": 100.0, "vin": "KMHC851HFLU123456"}},
    "ev6-77": {"nimi": "Kia EV6 77,4 kWh 2022 (NMC, 800 V)", "malli_id": "kia-ev6-77",
               "opts": {"chem": "NMC", "cells": 192, "nfp_kwh": 74.3, "bol_kwh": 77.4, "weak_cell": 150,
                        "vin": "KNACC81GFN5123456"}},
    "ev9-100": {"nimi": "Kia EV9 99,8 kWh 2025 (NMC, 800 V)", "malli_id": "kia-ev9-100",
                "opts": {"chem": "NMC", "cells": 152, "nfp_kwh": 97.3, "bol_kwh": 99.8, "weak_cell": 77,
                         "vin": "KNAKV81CFS5123456"}},
    "ev3-81": {"nimi": "Kia EV3 81,4 kWh 2025 (NMC)", "malli_id": "kia-ev3-81",
               "opts": {"chem": "NMC", "cells": 93, "nfp_kwh": 79.8, "bol_kwh": 81.4, "weak_cell": 31,
                        "vin": "KNAA181AFS5123456"}},
    "e208-50": {"nimi": "Peugeot e-208 50 kWh 2021 (NMC)", "malli_id": "peu-ecmp-50",
                "opts": {"chem": "NMC", "cells": 108, "nfp_kwh": 46.4, "bol_kwh": 50.0, "weak_cell": 64,
                         "vin": "VR3UKZKXZMT012345"}},
    "atto3-60": {"nimi": "BYD Atto 3 60,48 kWh 2023 (LFP)", "malli_id": "byd-atto3-60",
                 "opts": {"chem": "LFP", "cells": 126, "nfp_kwh": 56.5, "bol_kwh": 60.48, "weak_cell": 44,
                          "vin": "LGXCE4CB0P0012345"}},
    "leaf-40": {"nimi": "Nissan Leaf 40 kWh 2019 (NMC)", "malli_id": "nis-leaf-40",
                "opts": {"chem": "NMC", "cells": 96, "nfp_kwh": 36.4, "bol_kwh": 40.0, "weak_cell": 57,
                         "vin": "SJNFAAZE1U6012345"}},
    "leaf-24": {"nimi": "Nissan Leaf 24 kWh 2015 (LMO)", "malli_id": "nis-leaf-24",
                "opts": {"chem": "NMC", "cells": 96, "nfp_kwh": 19.1, "bol_kwh": 24.0, "weak_cell": 23,
                         "vin": "SJNFAAZE0U0123456"}},
    "id3-58": {"nimi": "Volkswagen ID.3 Pro 58 kWh 2021 (NMC)", "malli_id": "vw-meb-58",
               "opts": {"chem": "NMC", "cells": 108, "nfp_kwh": 57.0, "bol_kwh": 62.0, "weak_cell": 77,
                        "vin": "WVWZZZE1ZMP012345"}},
    "id7-86": {"nimi": "Volkswagen ID.7 GTX 86 kWh 2026 (NMC)", "malli_id": "vw-meb-86",
               "opts": {"chem": "NMC", "cells": 104, "nfp_kwh": 88.4, "bol_kwh": 91.0, "weak_cell": 52,
                        "vin": "WVWZZZEDZTP012345"}},
    "ariya-87": {"nimi": "Nissan Ariya 87 kWh 2023 (NMC)", "malli_id": "nis-ariya-87",
                 "opts": {"chem": "NMC", "cells": 96, "nfp_kwh": 86.5, "bol_kwh": 91.0, "weak_cell": 40,
                          "vin": "JN1FAAFE0U0012345"}},
    "enyaq-77": {"nimi": "Škoda Enyaq 80 77 kWh 2022 (NMC)", "malli_id": "skoda-meb-77",
                 "opts": {"chem": "NMC", "cells": 96, "nfp_kwh": 76.1, "bol_kwh": 82.0, "weak_cell": 18,
                          "vin": "TMBJC9NY5NF012345"}},
    "q4-77": {"nimi": "Audi Q4 40 e-tron 77 kWh 2022 (NMC)", "malli_id": "audi-meb-77",
              "opts": {"chem": "NMC", "cells": 96, "nfp_kwh": 77.4, "bol_kwh": 82.0, "weak_cell": 61,
                       "vin": "WAUZZZFZ5NP012345"}},
    "born-58": {"nimi": "Cupra Born 58 kWh 2022 (NMC)", "malli_id": "cupra-meb-58",
                "opts": {"chem": "NMC", "cells": 108, "nfp_kwh": 56.2, "bol_kwh": 62.0, "weak_cell": 90,
                         "vin": "VSSZZZK1ZNP012345"}},
    "mg4-64": {"nimi": "MG4 Electric 64 kWh 2023 (NMC)", "malli_id": "mg4-64",
               "opts": {"chem": "NMC", "cells": 104, "nfp_kwh": 60.8, "bol_kwh": 64.0, "weak_cell": 33,
                        "vin": "LSJWH4092PN012345"}},
    "mgzs-44": {"nimi": "MG ZS EV 44,5 kWh 2020 (NMC)", "malli_id": "mg-zs-44",
                "opts": {"chem": "NMC", "cells": 96, "nfp_kwh": 40.6, "bol_kwh": 44.5, "weak_cell": 50,
                         "vin": "LSJA24U91LS012345"}},
}


class BatterySimulator(Source):
    name = "Esittelytila"
    simulated = True
    laatuseula = False    # simulaattori ei ole lukulaite: seula vain, kun testi sen erikseen kytkee

    def __init__(self, *, soc: float = 0.12, nfp_kwh: float = 75.6, bol_kwh: float = 80.5,
                 cells: int = 96, accel: float = 1.0, temp_c: float = 21.0,
                 weak_cell: int | None = 47, energy_format: str = "uusi", seed: int = 7,
                 chem: str = "NCA", vin: str | None = None, platform: str = "m3", bol_broadcast: bool = True,
                 sx_counter_swap: bool = False, sx_current_sign: int = 1,
                 leak_cell: int | None = None, leak_pct_day: float = 0.0, dc_kw: float = 110.0):
        super().__init__()
        self.leak_cell, self.leak_pct_day, self.dc_kw = leak_cell, leak_pct_day, dc_kw
        self.platform = platform
        self.sx_counter_swap = sx_counter_swap
        self.sx_current_sign = sx_current_sign
        self.rng = random.Random(seed)
        self.n = cells
        self.chem = chem
        self.curve = profiles.chemistry(self.chem)["ocv"]
        self.bol = bol_kwh
        self.bol_broadcast = bol_broadcast
        self.nfp = nfp_kwh
        self.buffer = round(nfp_kwh * 0.045, 2)
        self.accel = accel
        self.energy_format = energy_format
        self.r_pack = 0.072                      # ohmia
        self.temp = temp_c
        self.ambient = temp_c
        # kennoryhmien kapasiteetit (Ah) ja pieni hajonta
        avg_v = profiles.mean_ocv(self.chem, 0, 100)
        self.q_nom = nfp_kwh * 1000 / (cells * avg_v)
        self.q = [self.q_nom * (1 + self.rng.gauss(0, 0.004)) for _ in range(cells)]
        if weak_cell:
            self.q[weak_cell - 1] *= 0.975
        self.rest = []
        self.set_soc(soc)
        self.r_cell = [self.r_pack / cells * (1 + self.rng.gauss(0, 0.05)) for _ in range(cells)]
        self.mode = "park"               # park | drive | charge | sleep
        self.charge_kw = 7.0
        self.drive_kw = 15.0
        self.current = 0.0
        self.lepo_a = 0.35          # pysäköidyn, hereillä olevan auton virta (A); testit muuttavat tätä
        self.total_dis = 41250.0
        self.total_chg = 44410.0
        self.odo = 112_345.0
        self.vin = _vin_with_check(vin or ("5YJSA7E26HF654321" if platform == "sx" else "5YJ3E7EB0LF654321"))
        self.full_complete = False
        self.sim_t = time.time()
        self._mux401 = 0
        self.max_gap = max(5.0, 0.25 * accel)

    # -- ohjaus ---------------------------------------------------------
    def set_mode(self, mode: str, power_kw: float | None = None):
        self.mode = mode
        if power_kw is not None:
            if mode == "charge":
                self.charge_kw = power_kw
            elif mode == "drive":
                self.drive_kw = power_kw
        if mode != "charge":
            self.full_complete = False

    def set_accel(self, accel: float):
        self.accel = max(1.0, min(600.0, accel))
        self.max_gap = max(5.0, 0.25 * self.accel)

    def set_soc(self, soc: float):
        # Kennot ovat tasapainossa täyden akun päässä, kuten Teslan akuissa
        self.rest = [max(0.0, q - self.q_nom * (1 - soc)) for q in self.q]

    def now(self) -> float:
        return self.sim_t

    # -- fysiikka -------------------------------------------------------
    def _ocv(self, soc):
        s = min(100.0, max(0.0, soc * 100))
        i = min(9, int(s // 10))
        c = self.curve
        return c[i] + (c[i + 1] - c[i]) * (s - 10 * i) / 10

    def _cell_socs(self):
        return [r / q for r, q in zip(self.rest, self.q)]

    def _pack_voltage(self, current):
        return sum(self._ocv(s) - current * r for s, r in zip(self._cell_socs(), self.r_cell))

    def _leak(self, dt):
        """Itsepurkautuva kennoryhmä (vika): menettää varausta myös levossa."""
        if self.leak_cell and self.leak_pct_day:
            k = self.leak_cell - 1
            self.rest[k] = max(0.0, self.rest[k] - self.q[k] * self.leak_pct_day / 100 * dt / 86400)

    def _step(self, dt):
        socs = self._cell_socs()
        v_est = self._pack_voltage(self.current)
        if self.mode == "drive":
            p = self.drive_kw * (1 + 0.6 * self.rng.uniform(-1, 1))
            if self.rng.random() < 0.12:                    # jarrutusenergian palautus
                p = -0.5 * self.drive_kw
            self.current = p * 1000 / v_est
        elif self.mode == "kiihdytys":
            ph = (self.sim_t % 8.0)
            p = 140.0 if ph < 1.6 else (-25.0 if 5.5 <= ph < 6.5 else 10.0)
            self.current = p * 1000 / v_est
        elif self.mode == "pikalataus":
            smax = max(socs)
            if smax >= 0.95:
                self.current = 0.0
            else:
                soc = sum(socs) / self.n
                p = self.dc_kw if soc < 0.5 else max(20.0, self.dc_kw * (1 - (soc - 0.5) / 0.5 * 0.8))
                self.current = -p * 1000 / v_est
        elif self.mode == "charge":
            smax = max(socs)
            yla = getattr(self, "soc_yla", 0.999)    # akunhallinta lopettaa latauksen käyttöalueen ylärajalla
            if smax >= yla or self.full_complete:
                self.current = 0.0
                self.full_complete = True
            else:
                p = self.charge_kw
                if smax > yla - 0.069:                # vakiojännitevaihe
                    p *= max(0.15, (yla - smax) / 0.069)
                self.current = -p * 1000 / v_est
        elif self.mode == "park":
            self.current = self.lepo_a + self.rng.uniform(-0.05, 0.05)
        else:
            self.current = 0.0
        # tasapainotus lähellä täyttä akkua
        dq = self.current * dt / 3600
        for k in range(self.n):
            self.rest[k] = min(self.q[k], max(0.0, self.rest[k] - dq))
        if self.mode == "charge" and max(socs) > 0.95:
            avg = sum(socs) / self.n
            for k in range(self.n):
                if socs[k] > avg:
                    self.rest[k] -= min(0.0004 * dt, (socs[k] - avg) * self.q[k] * 0.5)
        e = abs(self.current) * v_est * dt / 3.6e6
        if self.current > 0:
            self.total_dis += e
        else:
            self.total_chg += e
        if self.mode == "drive":
            self.odo += dt * 90 / 3600
        elif self.mode == "kiihdytys":
            self.odo += dt * 50 / 3600
        self._leak(dt)
        heat = (self.current ** 2) * self.r_pack * dt / 400_000
        self.temp += heat - (self.temp - self.ambient) * dt / 7200

    # -- kehysten koodaus -----------------------------------------------
    def _hv_frame(self, pack_v, cur):
        if self.platform == "sx":
            b = bytearray(8)
            encode(b, 0, 16, pack_v, 0.01)
            put_bits(b, 16, 16, int(round(cur * self.sx_current_sign / -0.1)))
            return SX_HV, bytes(b)
        b = bytearray(8)
        encode(b, 0, 16, pack_v, 0.01)
        put_bits(b, 16, 16, int(round(cur / -0.1)))
        put_bits(b, 32, 16, int(round((cur - 822) / -0.05)))
        return ID_HV, bytes(b)

    def _sx_frames(self, t):
        """Model S 2012–2021 / Model X 2015–2021: voimalinjan väylän viestit."""
        out = []
        cur = self.current
        socs = self._cell_socs()
        volts = [self._ocv(x) - cur * r for x, r in zip(socs, self.r_cell)]
        out.append(self._hv_frame(sum(volts), cur))
        soc_avg = sum(socs) / self.n * 100
        ui = (soc_avg / 100 * self.nfp - self.buffer) / (self.nfp - self.buffer) * 100
        b = bytearray(8)
        encode(b, 0, 10, soc_avg, 0.1)
        encode(b, 10, 10, max(0.0, ui), 0.1)
        out.append((SX_SOC, bytes(b)))
        ner = soc_avg / 100 * self.nfp
        bits = 11 if self.energy_format == "sx11" else 10
        b = bytearray(8)
        for k, val in enumerate((self.nfp, ner, max(0.0, ner - self.buffer), ner * 1.01, self.nfp - ner)):
            encode(b, k * bits, bits, val, 0.1)
        encode(b, 5 * bits, 8, self.buffer, 0.1)
        if bits == 11:
            put_bits(b, 63, 1, 1 if self.full_complete else 0)
        out.append((SX_ENERGY, bytes(b)))
        pages = (self.n + 3) // 4
        for _ in range(8):
            m = self._mux401
            self._mux401 = (m + 1) % (pages + 8)
            b = bytearray(8)
            if m < pages:
                b[0] = m
                for k, v in enumerate(volts[m * 4: m * 4 + 4]):
                    put_bits(b, 8 + 14 * k, 14, int(round((v + self.rng.gauss(0, 0.0003)) / 0.000305)))
            else:
                b[0] = 24 + (m - pages)
                for k in range(4):
                    tc = self.temp + self.rng.uniform(-0.8, 0.8)
                    put_bits(b, 8 + 14 * k, 14, int(round(tc / 0.0122)) & 0x3FFF)
            out.append((SX_BRICKS, bytes(b)))
        dis, chg = int(self.total_dis * 1000), int(self.total_chg * 1000)
        if self.sx_counter_swap:
            dis, chg = chg, dis
        b = bytearray(8)
        put_bits(b, 0, 32, dis)
        put_bits(b, 32, 32, chg)
        out.append((ID_LIFETIME, bytes(b)))
        vin_b = self.vin.encode("ascii")
        for page, part in enumerate((vin_b[:7], vin_b[7:14], vin_b[14:17])):
            out.append((SX_VIN, bytes([page]) + part))
        b = bytearray(4)
        put_bits(b, 0, 32, int(self.odo / MILE_KM * 1000))
        out.append((SX_ODO, bytes(b)))
        out.append((SX_BATT_ODO, bytes(b)))
        return out

    def _frames(self, t):
        if self.platform == "sx":
            return self._sx_frames(t)
        out = []
        cur = self.current
        socs = self._cell_socs()
        volts = [self._ocv(s) - cur * r for s, r in zip(socs, self.r_cell)]
        pack_v = sum(volts)
        out.append(self._hv_frame(pack_v, cur))

        soc_avg = sum(socs) / self.n * 100
        b = bytearray(8)
        encode(b, 0, 10, min(socs) * 100, 0.1)
        # Oikeassa Model 3:ssa akunhallinnan "UI"-kenttä on noin 0,8 %-yksikköä keskiarvoa pienempi ja sisältää
        # suojavaran; auton näytön arvo lasketaan siitä (decoder._naytto_soc).
        encode(b, 10, 10, max(0.0, soc_avg - 0.8), 0.1)
        encode(b, 20, 10, max(socs) * 100, 0.1)
        encode(b, 30, 10, soc_avg, 0.1)
        # Osa ohjelmistoversioista ei täytä alkuperäisen energian kenttää (raaka-arvo 1 = 0,1 kWh)
        encode(b, 40, 10, self.bol if self.bol_broadcast else 0.1, 0.1)
        out.append((ID_SOC, bytes(b)))

        ner = soc_avg / 100 * self.nfp
        to_full = self.nfp - ner
        if self.energy_format == "uusi":
            b = bytearray(8)
            b[0] = 0
            encode(b, 16, 16, self.nfp, 0.02)
            encode(b, 32, 16, ner, 0.02)
            encode(b, 48, 16, ner * 1.01, 0.02)
            out.append((ID_ENERGY, bytes(b)))
            b = bytearray(8)
            b[0] = 1
            put_bits(b, 15, 1, 1 if self.full_complete else 0)
            encode(b, 16, 16, self.buffer, 0.01)
            encode(b, 32, 16, max(0.0, ner - self.buffer), 0.02)
            encode(b, 48, 16, to_full, 0.02)
            out.append((ID_ENERGY, bytes(b)))
            out.append((ID_ENERGY, bytes([2, 0x26, 2, 0x20, 2, 0x80, 0, 0])))
        else:
            b = bytearray(8)
            encode(b, 0, 11, self.nfp, 0.1)
            encode(b, 11, 11, ner, 0.1)
            encode(b, 22, 11, max(0.0, ner - self.buffer), 0.1)
            encode(b, 33, 11, ner * 1.01, 0.1)
            encode(b, 44, 11, to_full, 0.1)
            encode(b, 55, 8, self.buffer, 0.1)
            put_bits(b, 63, 1, 1 if self.full_complete else 0)
            out.append((ID_ENERGY, bytes(b)))

        b = bytearray(6)
        b[0] = 0
        b[2] = int(round((self.temp + 0.6 + 40) / 0.5))
        b[3] = int(round((self.temp - 0.6 + 40) / 0.5))
        out.append((ID_MINMAX, bytes(b)))
        b = bytearray(6)
        put_bits(b, 0, 2, 1)
        vmax, vmin = max(volts), min(volts)
        encode(b, 2, 12, vmax, 0.002)
        encode(b, 16, 12, vmin, 0.002)
        b[4] = volts.index(vmax)
        b[5] = volts.index(vmin)
        out.append((ID_MINMAX, bytes(b)))

        groups = (self.n + 2) // 3
        per_tick = 8
        for _ in range(per_tick):
            m = self._mux401
            self._mux401 = (m + 1) % groups
            b = bytearray(8)
            b[0] = m
            vals = volts[m * 3: m * 3 + 3]
            b[1] = 0x2A if len(vals) == 3 else 0x02
            for k, v in enumerate(vals):
                raw = int(round((v + self.rng.gauss(0, 0.0003)) / 0.0001))
                b[2 + 2 * k] = raw & 0xFF
                b[3 + 2 * k] = raw >> 8
            out.append((ID_BRICKS, bytes(b)))

        b = bytearray(8)
        put_bits(b, 0, 32, int(self.total_dis * 1000))
        put_bits(b, 32, 32, int(self.total_chg * 1000))
        out.append((ID_LIFETIME, bytes(b)))

        vin_b = self.vin.encode("ascii")
        parts = [b"\x00\x00\x00\x00" + vin_b[:3], vin_b[3:10], vin_b[10:17]]
        for mux, p in zip((0x10, 0x11, 0x12), parts):
            out.append((ID_VIN, bytes([mux]) + p))

        b = bytearray(4)
        put_bits(b, 0, 32, int(self.odo * 1000))
        out.append((ID_ODO, bytes(b)))
        out.append((ID_PACKCFG, bytes([1, 1, 178, 0, 0, 0, 0, 0])))

        b = bytearray(8)
        ps = {"drive": 3, "charge": 1, "park": 2}.get(self.mode, 0)
        put_bits(b, 1, 2, ps)
        encode(b, 3, 12, 90.0 if self.mode == "drive" else 0.0, 0.08, -40)
        out.append((ID_TAXI, bytes(b)))
        return out

    # -- ajosilmukka ----------------------------------------------------
    def _run(self):
        self.status = "Esittelytila käynnissä"
        self.info = {"sovitin": "Simuloitu " + getattr(self, "car_name", {"hkmc": "Hyundai Kona Electric", "leaf": "Nissan Leaf",
                                                                     "meb": "Volkswagen ID.3", "mg": "MG4",
                                                                     "ariya": "Nissan Ariya",
                                                                     "ecmp": "Peugeot e-208",
                                                                     "byd": "BYD Atto 3"}.get(
                                                               self.platform, "Model 3 Long Range 2020")),
                     "portti": "-", "suodatus": True}
        tick = 0.1
        while not self._stop.is_set():
            if self._scan_req:
                secs, self._scan_req = self._scan_req, None
                self.scanning_until = self.sim_t + secs * self.accel
            t0 = time.time()
            dt = tick * self.accel
            if self.mode != "sleep":
                half = dt / 2
                for sub in range(2):
                    self._step(half)
                    self.sim_t += half
                    cb = self._cb          # testit voivat katkaista syötön kesken kierroksen
                    if sub == 0 and cb:
                        cid, data = self._hv_frame(self._pack_voltage(self.current), self.current)
                        cb(self.sim_t, cid, data)
                cb = self._cb
                if cb:
                    for cid, data in self._frames(self.sim_t):
                        cb(self.sim_t, cid, data)
            else:
                self._leak(dt)
                self.sim_t += dt
            spent = time.time() - t0
            self._stop.wait(max(0.0, tick - spent))
        self.status = "Ei yhteyttä"


class HkmcSimulator(BatterySimulator):
    """Hyundai ja Kia: akunhallinta vastaa kyselyihin (simuloitu vastaus samassa muodossa kuin oikea auto)."""

    def __init__(self, *, ryhma: str, lyhyt_sivu: int = 0, bms_soh: float | None = None, **kw):
        kw.setdefault("platform", "hkmc")
        super().__init__(**kw)
        self.ryhma = ryhma
        self.bms_soh = bms_soh
        self.lyhyt_sivu = lyhyt_sivu        # testit: akunhallinta jättää kennosivun lopusta näin monta tavua pois
        self.r_pack = 0.072 * self.n / 96
        self.r_cell = [self.r_pack / self.n * (1 + self.rng.gauss(0, 0.05)) for _ in range(self.n)]
        self._page = 0

    def _volts(self, cur):
        return [self._ocv(s) - cur * r for s, r in zip(self._cell_socs(), self.r_cell)]

    def _hv_frame(self, pack_v, cur):
        from . import hkmc
        vs = self._volts(cur)
        hi = max(range(self.n), key=lambda k: vs[k])
        lo = min(range(self.n), key=lambda k: vs[k])
        soc = sum(self._cell_socs()) / self.n * 100
        return hkmc.P_MAIN, hkmc.encode_main(
            soc=soc, v=pack_v, i=cur, t_max=self.temp + 0.4, t_min=self.temp - 0.4,
            c_max=vs[hi], c_max_no=hi + 1, c_min=vs[lo], c_min_no=lo + 1,
            cec=self.total_chg, ced=self.total_dis, charging=self.current < -0.5)

    def _frames(self, t):
        from . import hkmc
        vs = self._volts(self.current)
        out = []
        g = hkmc.RYHMAT[self.ryhma]
        pages = g["sivut"] if self.ryhma != "egmp" else min(6, -(-self.n // 32))
        for k in range(pages):
            chunk = vs[k * 32:(k + 1) * 32]
            if chunk:
                sivu = hkmc.encode_cells(chunk)
                out.append((hkmc.P_CELLS[k], sivu[:len(sivu) - self.lyhyt_sivu] if self.lyhyt_sivu else sivu))
        soc = sum(self._cell_socs()) / self.n * 100
        extra = vs[96:98] if g["lisakennot"] else ()
        # bms_soh: akunhallinnan ilmoittama kunto, joka voi olla jumissa 100 %:ssa (Ioniq 38 kWh oikeassa autossa)
        soh = self.bms_soh if self.bms_soh is not None else self.nfp / self.bol * 100
        out.append((hkmc.P_STATUS, hkmc.encode_status(soh=soh, soc_disp=min(100.0, soc),
                                                      extra=extra)))
        self._page += 1
        if self._page % 20 == 1:
            out.append((hkmc.P_VIN, b"\x01" + self.vin.encode("ascii")))
            out.append((hkmc.P_ODO, hkmc.encode_odo(self.odo)))
        return out


class LeafSimulator(HkmcSimulator):
    """Nissan Leaf: akunhallinta (LBC) vastaa ryhmäkyselyihin; 96 kennoa, kennojännitteet 1 mV:n tarkkuudella."""

    def __init__(self, *, ze1: bool = True, ref_ah: float | None = None, raw_sign: int = -1, **kw):
        kw.setdefault("platform", "leaf")
        super().__init__(ryhma="kona", **kw)
        self.ze1, self.raw_sign = ze1, raw_sign
        self.ref_ah = ref_ah or self.bol * 1000 / (96 * 3.7)

    def _hv_frame(self, pack_v, cur):
        from . import leaf
        soc = sum(self._cell_socs()) / self.n * 100
        return leaf.L_MAIN, leaf.encode_main(soc=soc, v=pack_v, i=cur, ah=self.ref_ah * self.nfp / self.bol,
                                             ze1=self.ze1, sign=self.raw_sign)

    def _frames(self, t):
        from . import leaf
        vs = self._volts(self.current)
        out = [(leaf.L_CELLS, leaf.encode_cells(vs, self._pack_voltage(self.current))),
               (leaf.L_TEMP, leaf.encode_temps([self.temp + 0.4, self.temp - 0.4, None, self.temp]))]
        if self.ze1:
            out.append((leaf.L_SOH, leaf.encode_soh(self.nfp / self.bol * 100)))
        self._page += 1
        if self._page % 20 == 1:
            out.append((leaf.L_VIN, leaf.encode_vin(self.vin)))
            out.append((leaf.L_ODO, leaf.encode_odo(self.odo)))
        return out


class MebSimulator(HkmcSimulator):
    """Volkswagen-konsernin MEB: jokainen arvo ja kenno kysytään omalla kyselyllään."""

    def __init__(self, *, soc_siirto: float = 0.0, **kw):
        kw.setdefault("platform", "meb")
        super().__init__(ryhma="kona", **kw)
        # Testit: akunhallinta ilmoittaa varaustilan näin monta %-yksikköä väärin (uudemman ohjelmiston poikkeama)
        self.soc_siirto = soc_siirto

    def _hv_frame(self, pack_v, cur):
        from . import meb
        cb = self._cb
        if cb:
            cb(self.sim_t, meb.M_V, meb.encode(meb.M_V, v=pack_v))
        return meb.M_I, meb.encode(meb.M_I, i=cur)

    def _frames(self, t):
        from . import meb
        vs = self._volts(self.current)
        soc = sum(self._cell_socs()) / self.n * 100
        out = [(meb.M_CELL0 + k, meb.encode(meb.M_CELL0 + k, v=v)) for k, v in enumerate(vs)]
        if self.n < meb.MAX_CELLS:
            out.append((meb.M_CELL0 + self.n, meb.encode(meb.M_CELL0 + self.n, v=None)))
        out += [(meb.M_SOC, meb.encode(meb.M_SOC, soc=max(0.0, min(100.0, soc + self.soc_siirto)))),
                (meb.M_TMAX, meb.encode(meb.M_TMAX, c=self.temp + 0.4)),
                (meb.M_TMIN, meb.encode(meb.M_TMIN, c=self.temp - 0.4))]
        self._page += 1
        if self._page % 20 == 1:
            out += [(meb.M_VIN, meb.encode(meb.M_VIN, vin=self.vin)),
                    (meb.M_ODO, meb.encode(meb.M_ODO, km=self.odo)),
                    (meb.M_LIFE, meb.encode(meb.M_LIFE, chg=self.total_chg, dis=self.total_dis)),
                    (meb.M_SOH, meb.encode(meb.M_SOH, soh=self.nfp / self.bol * 100)),
                    (meb.M_ENERGY, meb.encode(meb.M_ENERGY, kwh=self.nfp))]
        return out


class AriyaSimulator(HkmcSimulator):
    """Nissan Ariya: jokainen arvo ja kenno kysytään omalla kyselyllään (29-bittinen väylä)."""

    def __init__(self, *, model: dict | None = None, **kw):
        kw.setdefault("platform", "ariya")
        super().__init__(ryhma="kona", **kw)
        self.model = model or {}

    def _hv_frame(self, pack_v, cur):
        from . import ariya
        cb = self._cb
        if cb:
            cb(self.sim_t, ariya.A_V, ariya.encode(ariya.A_V, v=pack_v))
        return ariya.A_I, ariya.encode(ariya.A_I, i=cur)

    def _frames(self, t):
        from . import ariya
        vs = self._volts(self.current)
        soc = sum(self._cell_socs()) / self.n * 100
        out = [(ariya.A_CELL0 + k, ariya.encode(ariya.A_CELL0 + k, v=v)) for k, v in enumerate(vs[:ariya.MAX_CELLS])]
        out += [(ariya.A_SOC, ariya.encode(ariya.A_SOC, soc=min(100.0, soc))),
                (ariya.A_TMIN, ariya.encode(ariya.A_TMIN, c=self.temp - 0.4)),
                (ariya.A_TMAX, ariya.encode(ariya.A_TMAX, c=self.temp + 0.4))]
        self._page += 1
        if self._page % 20 == 1:
            soh = self.bms_soh if self.bms_soh is not None else self.nfp / self.bol * 100
            out += [(ariya.A_VIN, ariya.encode(ariya.A_VIN, vin=self.vin)),
                    (ariya.A_ODO, ariya.encode(ariya.A_ODO, km=self.odo)),
                    (ariya.A_SOH, ariya.encode(ariya.A_SOH, soh=soh)),
                    (ariya.A_ENERGY, ariya.encode(ariya.A_ENERGY, kwh=self.nfp * min(100.0, soc) / 100))]
        return out


class EcmpSimulator(HkmcSimulator):
    """Stellantis e-CMP: kaikki kennot yhdellä pitkällä vastauksella (120 paikkaa, mV), virran raaka-arvo
    positiivinen latauksessa (ecmp.encode)."""

    def __init__(self, *, model: dict | None = None, raw_sign: int = -1, **kw):
        kw.setdefault("platform", "ecmp")
        super().__init__(ryhma="kona", **kw)
        self.model = model or {}
        self.raw_sign = raw_sign

    def _hv_frame(self, pack_v, cur):
        from . import ecmp
        cb = self._cb
        if cb:
            cb(self.sim_t, ecmp.E_V, ecmp.encode(ecmp.E_V, v=pack_v))
        return ecmp.E_I, ecmp.encode(ecmp.E_I, i=cur, sign=self.raw_sign)

    def _frames(self, t):
        from . import ecmp
        vs = self._volts(self.current)
        soc = sum(self._cell_socs()) / self.n * 100
        out = [(ecmp.E_CELLS, ecmp.encode(ecmp.E_CELLS, volts=vs)),
               (ecmp.E_SOC, ecmp.encode(ecmp.E_SOC, soc=max(0.0, min(100.0, soc)))),
               (ecmp.E_TMAX, ecmp.encode(ecmp.E_TMAX, c=self.temp + 0.4)),
               (ecmp.E_TMIN, ecmp.encode(ecmp.E_TMIN, c=self.temp - 0.4))]
        self._page += 1
        if self._page % 20 == 1:
            soh = self.bms_soh if self.bms_soh is not None else self.nfp / self.bol * 100
            out += [(ecmp.E_VIN, ecmp.encode(ecmp.E_VIN, vin=self.vin)),
                    (ecmp.E_ODO, ecmp.encode(ecmp.E_ODO, km=self.odo)),
                    (ecmp.E_SOH, ecmp.encode(ecmp.E_SOH, soh=soh)),
                    (ecmp.E_ENERGY, ecmp.encode(ecmp.E_ENERGY, kwh=self.nfp * min(100.0, soc) / 100))]
        return out


class BydSimulator(HkmcSimulator):
    """BYD e-Platform 3.0: kennojännitteet lohkoittain (lohkon matalin ja korkein kenno), arvot pienessä
    tavujärjestyksessä, jännite 1 V:n ja varaustila 0,01 %:n tarkkuudella (byd.encode)."""
    LOHKOT = 10

    def __init__(self, *, model: dict | None = None, raw_sign: int = 1, **kw):
        kw.setdefault("platform", "byd")
        super().__init__(ryhma="kona", **kw)
        self.model = model or {}
        self.raw_sign = raw_sign

    def _hv_frame(self, pack_v, cur):
        from . import byd
        cb = self._cb
        if cb:
            cb(self.sim_t, byd.B_V, byd.encode(byd.B_V, v=pack_v))
        return byd.B_I, byd.encode(byd.B_I, i=cur, sign=self.raw_sign)

    def _frames(self, t):
        from . import byd
        vs = self._volts(self.current)
        out = []
        for k in range(self.LOHKOT):
            osa = vs[round(k * self.n / self.LOHKOT):round((k + 1) * self.n / self.LOHKOT)] or vs[-1:]
            out += [(byd.B_OSA0 + 2 * k, byd.encode(byd.B_OSA0, v=min(osa))),
                    (byd.B_OSA0 + 2 * k + 1, byd.encode(byd.B_OSA0, v=max(osa)))]
        soc = max(0.0, min(100.0, sum(self._cell_socs()) / self.n * 100))
        ah0 = self.bol * 1000 / (self.n * 3.2)
        soh = self.bms_soh if self.bms_soh is not None else self.nfp / self.bol * 100
        out += [(byd.B_CAP, byd.encode(byd.B_CAP, soc=soc, ah=ah0 * min(soh, 100.0) / 100)),
                (byd.B_SOC, byd.encode(byd.B_SOC, soc=soc)), (byd.B_TEMP, byd.encode(byd.B_TEMP, c=self.temp)),
                (byd.B_CMIN, byd.encode(byd.B_CMIN, v=min(vs))), (byd.B_CMAX, byd.encode(byd.B_CMAX, v=max(vs)))]
        self._page += 1
        if self._page % 20 == 1:
            out += [(byd.B_VIN, byd.encode(byd.B_VIN, vin=self.vin)), (byd.B_ODO, byd.encode(byd.B_ODO, km=self.odo)),
                    (byd.B_CAP0, byd.encode(byd.B_CAP0, soc=soc, ah=ah0)),
                    (byd.B_AH_CHG, byd.encode(byd.B_AH_CHG, n=24915)), (byd.B_AH_DCH, byd.encode(byd.B_AH_DCH, n=25163)),
                    (byd.B_KWH_CHG, byd.encode(byd.B_KWH_CHG, n=10045)),
                    (byd.B_KWH_DCH, byd.encode(byd.B_KWH_DCH, n=10266))]
        return out


class MgSimulator(HkmcSimulator):
    """MG: akunhallinta vastaa kyselyihin; kennojännitteet lohkoittain (lohkon matalin ja korkein kenno)."""

    def __init__(self, *, model: dict | None = None, **kw):
        from . import mg
        kw.setdefault("platform", "mg")
        super().__init__(ryhma="kona", **kw)
        self.model = model or {}
        self.g = mg.ryhma(self.model) if self.model else mg.RYHMAT["mg4"]
        self.soc_ikkuna = tuple(self.model.get("soc_ikkuna") or (25.0, 930.0))
        # Oikea MG lopettaa latauksen akunhallinnan käyttöalueen ylärajalle (näytöllä 100 %)
        self.soc_yla = min(0.999, self.soc_ikkuna[1] / 1000 + 0.004)

    def _hv_frame(self, pack_v, cur):
        from . import mg
        cb = self._cb
        if cb:
            cb(self.sim_t, mg.M_V, mg.encode(mg.M_V, v=pack_v))
        return mg.M_I, mg.encode(mg.M_I, i=cur)

    def _frames(self, t):
        from . import mg
        vs = self._volts(self.current)
        lohkot = self.g["lohkot"]
        out = []
        for k in range(lohkot):
            osa = vs[round(k * self.n / lohkot):round((k + 1) * self.n / lohkot)] or vs[-1:]
            out.append((mg.M_BLK0 + k, mg.encode(mg.M_BLK0 + k, vmin=min(osa), vmax=max(osa),
                                                 tmin=self.temp - 0.5, tmax=self.temp + 0.5)))
        raw = sum(self._cell_socs()) / self.n * 100
        ala, yla = self.soc_ikkuna
        if self.g["soc"] == "ui":
            ui = (raw * 10 - ala) * 100 / (yla - ala)
            out.append((mg.M_SOC_UI, mg.encode(mg.M_SOC_UI, ui=max(0.0, min(100.0, ui)))))
        else:
            out.append((mg.M_SOC_RAW, mg.encode(mg.M_SOC_RAW, raw=max(0.0, min(100.0, raw)))))
        out += [(mg.M_TEMP, mg.encode(mg.M_TEMP, c=self.temp)),
                (mg.M_CMAX, mg.encode(mg.M_CMAX, v=max(vs))), (mg.M_CMIN, mg.encode(mg.M_CMIN, v=min(vs)))]
        self._page += 1
        if self._page % 20 == 1:
            out += [(mg.M_VIN, mg.encode(mg.M_VIN, vin=self.vin)),
                    (mg.M_ODO, mg.encode(mg.M_ODO, km=self.odo)),
                    (mg.M_SOH, mg.encode(mg.M_SOH, soh=self.nfp / self.bol * 100))]
        return out
