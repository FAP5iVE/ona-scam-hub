from typing import Literal

QueueKind = Literal["report", "appeal", "merchant_verification", "review_comment"]
ModerationDecision = Literal["accept", "reject"]
QUEUE_ORDER: tuple[QueueKind, ...] = ("report", "appeal", "merchant_verification", "review_comment")
