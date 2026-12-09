from cityagent.skills.haike_residences import build_tower, verify_tower


def build_building(spec):
    return build_tower(spec)


def run_tests(building):
    verify_tower(building)
