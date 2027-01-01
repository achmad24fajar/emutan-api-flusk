from models import Directory

def _descendants(root, owner_id):
    all_dirs = Directory.query.filter_by(owner_id=owner_id)
    children_of = {}
    for d in all_dirs:
        if d.parent_id is not None:
            children_of.setdefault(d.parent_id, []).append(d)

    result = []
    stack = [root]
    while stack:
        current = stack.pop()
        for child in children_of.get(current.id, []):
            result.append(child)
            stack.append(child)
    return result