"""Launch Base specialization of the shared collision-aware moving platforms."""
from icz_platforms import IcePlatforms


class LaunchPlatforms(IcePlatforms):
    PLACEMENT_NAMES=('Platform','LBZPlatform','MovingPlatform','LBZMovingPlatform')
