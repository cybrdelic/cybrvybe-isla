"""Verify free travel on preset 32 from a private --momentum-check run."""
from math import dist, hypot
from pathlib import Path
import sys
from typing import NamedTuple


class Pose(NamedTuple):
    frame: float
    stunt: float
    elapsed: float
    x: float
    y: float
    z: float
    vx: float
    vz: float
    grounded: float


def check(folder):
    rows = [Pose(*map(float, line.split('] Motion ')[1].split()))
            for line in (folder/'game.log').read_text().splitlines() if '] Motion ' in line]
    assert rows and rows[0].frame == 15, 'No recorded takeoff'
    first = next(i for i, row in enumerate(rows) if row.stunt == 2)
    start = rows[first-1]
    speed = hypot(start.vx, start.vz)
    assert speed > .55, 'Started from rest'
    land = next(row for row in rows[first:] if row.stunt == 0 and row.grounded)
    flight = [p for p in rows[first:] if p.stunt == 2 and .216 <= p.elapsed <= .936]
    assert len(flight) >= 5
    # Integrate at constant horizontal speed independently of the solver.
    def error(p, t):
        return dist((p.x,p.z), (start.x + t*start.vx, start.z + t*start.vz))
    drift = max(error(p, p.elapsed) for p in flight)
    landing = error(land, 1.2)
    lift = max(p.y for p in flight)-max(start.y, land.y)
    print(folder.name, 'entry m/s', round(speed, 3), 'travel m',
          round(dist((start.x,start.z),(land.x,land.z)), 3), 'predicted m', round(speed*1.2, 3),
          'peak above higher endpoint m', round(lift, 3), 'max flight error m',
          round(drift, 3), 'landing error m', round(landing, 3))
    # Allow one 50 ms game tick for phase alignment plus 2 cm of foot placement.
    tolerance = speed*.05 + .02
    assert drift < tolerance and landing < tolerance and lift > .40
    print('PASS moving front flip, input released, grounded')


if __name__ == '__main__':
    check(Path(sys.argv[1]))
