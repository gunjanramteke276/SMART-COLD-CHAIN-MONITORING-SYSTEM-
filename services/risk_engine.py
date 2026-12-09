"""Backward-compatible facade for the machine-learning prediction engine."""
from services.prediction_service import PredictionService


class ColdChainRiskEngine:
    """Preserve the legacy evaluator import and response contract."""

    @classmethod
    def evaluate(cls, device, refrigerator=None, latest=None):
        result = PredictionService.evaluate_environment(device, refrigerator, latest)
        refrigerator_id = refrigerator.id if refrigerator else device.refrigerator_id
        result["vaccine_risks"] = PredictionService.evaluate_vaccine_risks(
            refrigerator_id=refrigerator_id
        )["items"][:5]
        return result
