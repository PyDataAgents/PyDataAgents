import os
import pytest

pytest.importorskip("EasyFEA")

import matplotlib
#matplotlib.use("Agg")  # non-GUI backend, comment if you want to see the plots
import matplotlib.pyplot as plt

from EasyFEA import ElemType, Matplotlib, Models, Simulations
from EasyFEA.Geoms import Domain

@pytest.mark.skipif(os.getenv("CI") == "true", reason="Skipped in CI environment")
def test_000():
    # ----------------------------------------------
    # Mesh
    # ----------------------------------------------
    L = 120  # mm
    h = 13

    domain = Domain((0, 0), (L, h), h / 3)
    mesh = domain.Mesh_2D([], ElemType.QUAD9, isOrganised=True)
    Matplotlib.Plot_Mesh(mesh)

    # ----------------------------------------------
    # Simulation
    # ----------------------------------------------
    E = 210000  # MPa
    v = 0.3
    F = -800  # N

    mat = Models.Elastic.Isotropic(2, E, v, planeStress=True, thickness=h)

    simu = Simulations.Elastic(mesh, mat)

    nodesX0 = mesh.Nodes_Conditions(lambda x, y, z: x == 0)
    nodesXL = mesh.Nodes_Conditions(lambda x, y, z: x == L)

    simu.add_dirichlet(nodesX0, [0, 0], ["x", "y"])
    simu.add_surfLoad(nodesXL, [F / h / h], ["y"])

    simu.Solve()

    # ----------------------------------------------
    # Results
    # ----------------------------------------------
    Matplotlib.Plot_Mesh(simu, deformFactor=10)
    Matplotlib.Plot_BoundaryConditions(simu)
    Matplotlib.Plot(simu, "uy", plotMesh=True)
    Matplotlib.Plot(simu, "Svm", plotMesh=True, nColors=11)
    
    plt.show()