"""Several copies of a model, each trained with different luck. Their average is steadier than one copy."""


class Average:
    def __init__(self, models):
        self.models = models

    def predict(self, x):
        return sum(m.predict(x) for m in self.models) / len(self.models)
