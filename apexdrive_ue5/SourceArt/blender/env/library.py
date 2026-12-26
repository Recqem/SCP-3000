"""Все меши окружения по именам игры (Tree_0, House_2 …), см. PropName и PropVariants в ApexCore/Scenery.cpp."""
from env import buildings, trees

ORDER = ["BeechA", "BeechB", "OakA", "BirchA", "BirchB", "ElmSparse"]


def makers(leaves):
    """Имя -> функция, которая строит сетку. leaves — папка с leaves.json."""
    s = trees.shapes(leaves)
    m = {f"Tree_{i}": (lambda k=k: trees.build(k, s)) for i, k in enumerate(ORDER)}
    m["Sapling_0"] = lambda: trees.build("Sapling", s)
    m["Bush_0"], m["Bush_1"] = (lambda: trees.build("BushA", s)), (lambda: trees.build("BushB", s))
    m.update({f"House_{i}": (lambda i=i: buildings.house(i)) for i in range(3)})
    m.update({f"Wall_{i}": (lambda i=i: buildings.drystone(i)) for i in range(2)})
    m.update({f"Grass_{i}": (lambda i=i: trees.turf(i)) for i in range(3)})
    m["Fence_0"] = buildings.fence
    m["Rail_0"] = buildings.rail
    m.update({f"Block_{i}": (lambda i=i: buildings.block(i)) for i in range(4)})
    m.update({f"LeafPile_{i}": (lambda i=i: buildings.leafpile(i, s)) for i in range(2)})
    return m
