from it_matcher.repositories.likes import LikeRepository, LikeUpsertResult
from it_matcher.repositories.matches import MatchCreateResult, MatchRepository
from it_matcher.repositories.matching import CandidateView, MatchingRepository
from it_matcher.repositories.projects import ProjectRepository
from it_matcher.repositories.users import UserRepository
from it_matcher.repositories.viewed_profiles import ViewedProfileRepository

__all__ = [
    "CandidateView",
    "LikeRepository",
    "LikeUpsertResult",
    "MatchCreateResult",
    "MatchRepository",
    "MatchingRepository",
    "ProjectRepository",
    "UserRepository",
    "ViewedProfileRepository",
]
