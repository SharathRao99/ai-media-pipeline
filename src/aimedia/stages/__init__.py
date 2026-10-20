"""Built-in stages, in pipeline order. Add your own by appending a Stage subclass."""
from .assemble import AssembleStage
from .audio import AudioStage
from .clips import ClipsStage
from .keyframes import KeyframesStage

STAGES = {s.name: s for s in (KeyframesStage(), AudioStage(), ClipsStage(), AssembleStage())}
ORDER = list(STAGES)
