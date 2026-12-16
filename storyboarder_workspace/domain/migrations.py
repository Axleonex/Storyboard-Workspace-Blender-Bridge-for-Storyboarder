from .model import Project
def load_document(text):
    # Unknown future schemas are rejected, never destructively guessed.
    return Project.loads(text)

