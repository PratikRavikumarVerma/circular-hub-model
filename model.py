"""Agent-based model of construction material reuse with one regional hub.

One step is one week. All quantities are tonnes of one generic reusable material.
All parameter values are illustrative, not calibrated to real data.
"""
from dataclasses import dataclass
from math import hypot

import mesa


@dataclass
class Lot:
    """A batch of salvaged material available in one place."""
    tonnes: float
    quality: float  # 0 (poor) to 1 (as new)
    pos: tuple      # where it is now, km
    week: int       # week it was released
    at_hub: bool = False


def distance(a, b):
    return hypot(a[0] - b[0], a[1] - b[1])


class DemolitionSite(mesa.Agent):
    """Releases an equal lot of material each week while demolition runs."""

    def __init__(self, model):
        super().__init__(model)
        r = model.random
        self.pos_km = (r.uniform(0, model.area_km), r.uniform(0, model.area_km))
        self.start = r.randint(1, model.last_start)
        self.duration = r.randint(2, 8)
        self.weekly_tonnes = r.uniform(5, 25)
        self.quality = r.uniform(0.3, 1.0)

    def release(self):
        if self.start <= self.model.week < self.start + self.duration:
            self.model.released += self.weekly_tonnes
            return [Lot(self.weekly_tonnes, self.quality, self.pos_km, self.model.week)]
        return []


class Project(mesa.Agent):
    """Needs material by a due week. Buys new material for any shortfall."""

    def __init__(self, model):
        super().__init__(model)
        r = model.random
        self.pos_km = (r.uniform(0, model.area_km), r.uniform(0, model.area_km))
        self.need_week = r.randint(1, model.last_start)
        self.due_week = self.need_week + model.wait_weeks
        self.demand = r.uniform(20, 120)
        self.min_quality = r.uniform(0.3, 0.8)
        # Drawn now so every scenario with the same seed faces the same projects.
        self.reluctance = r.random()
        self.wants_reuse = None  # decided when the project starts looking
        self.received = 0.0
        self.closed = False

    @property
    def shortfall(self):
        return self.demand - self.received

    def is_looking(self):
        opens = self.need_week - self.model.early_weeks
        if self.closed or self.model.week < opens:
            return False
        if self.wants_reuse is None:
            self.wants_reuse = self.reluctance < self.model.adoption
        return self.wants_reuse

    def source(self, lots):
        """Take suitable material, nearest first, until demand is met."""
        m = self.model
        suitable = [
            lot for lot in lots
            if lot.tonnes > 0 and lot.quality >= self.min_quality
            and distance(lot.pos, self.pos_km) <= m.max_distance_km
        ]
        for lot in sorted(suitable, key=lambda x: distance(x.pos, self.pos_km)):
            take = min(lot.tonnes, self.shortfall)
            if take <= 0:
                break
            lot.tonnes -= take
            self.received += take
            m.reused += take
            m.tonne_km += take * distance(lot.pos, self.pos_km)
            if lot.at_hub:
                m.reused_via_hub += take

    def close_if_due(self):
        if self.closed or self.model.week < self.due_week:
            return
        self.closed = True
        self.model.demanded += self.demand
        self.model.bought_new += self.shortfall


class Hub(mesa.Agent):
    """Stores unclaimed material up to a capacity and a maximum age."""

    def __init__(self, model, capacity):
        super().__init__(model)
        self.pos_km = (model.area_km / 2, model.area_km / 2)
        self.capacity = capacity
        self.lots = []

    @property
    def stock(self):
        return sum(lot.tonnes for lot in self.lots)

    def discard_old(self):
        m = self.model
        old = [x for x in self.lots if m.week - x.week > m.max_storage_weeks]
        m.recycled += sum(x.tonnes for x in old)
        self.lots = [x for x in self.lots if x not in old and x.tonnes > 0]

    def accept(self, lot):
        """Store what fits and return the tonnes that did not."""
        stored = min(lot.tonnes, max(0.0, self.capacity - self.stock))
        if stored > 0:
            self.model.tonne_km += stored * distance(lot.pos, self.pos_km)
            self.lots.append(Lot(stored, lot.quality, self.pos_km, lot.week, True))
        return lot.tonnes - stored


class CircularHubModel(mesa.Model):
    def __init__(self, hub_capacity=300, early_weeks=0, n_sites=60, n_projects=60,
                 weeks=156, wait_weeks=4, max_storage_weeks=26, area_km=100,
                 max_distance_km=60, initial_adoption=0.5, learning_rate=0.05,
                 rng=None):
        super().__init__(rng=rng)
        self.week = 0
        self.weeks = weeks
        self.early_weeks = early_weeks
        self.wait_weeks = wait_weeks
        self.max_storage_weeks = max_storage_weeks
        self.area_km = area_km
        self.max_distance_km = max_distance_km
        self.last_start = weeks - 10  # leaves time for every agent to finish

        # System dynamics part: adoption is a stock between 0 and 1.
        self.adoption = initial_adoption
        self.learning_rate = learning_rate

        self.released = self.reused = self.reused_via_hub = self.recycled = 0.0
        self.demanded = self.bought_new = self.tonne_km = 0.0

        self.sites = [DemolitionSite(self) for _ in range(n_sites)]
        self.projects = [Project(self) for _ in range(n_projects)]
        self.hub = Hub(self, hub_capacity)

        self.datacollector = mesa.DataCollector({
            "week": "week", "adoption": "adoption", "reused": "reused",
            "recycled": "recycled", "hub_stock": lambda m: m.hub.stock,
        })

    def step(self):
        self.week += 1
        self.hub.discard_old()

        # 1. Supply: sites release this week's material.
        new_lots = [lot for site in self.sites for lot in site.release()]

        # 2. Matching: most urgent project chooses first.
        looking = [p for p in self.projects if p.is_looking()]
        for project in sorted(looking, key=lambda p: p.due_week):
            project.source(new_lots + self.hub.lots)

        # 3. Leftovers go to the hub; what does not fit is recycled.
        for lot in new_lots:
            self.recycled += self.hub.accept(lot)

        # 4. Projects at their deadline close, buying new for any shortfall.
        closing = [p for p in self.projects
                   if not p.closed and self.week >= p.due_week]
        for project in closing:
            project.close_if_due()

        # 5. Feedback: adoption drifts towards the fill rate reuse projects got.
        tried = [p for p in closing if p.wants_reuse]
        if tried:
            fill_rate = sum(p.received for p in tried) / sum(p.demand for p in tried)
            self.adoption += self.learning_rate * (fill_rate - self.adoption)

        self.datacollector.collect(self)

    def run(self):
        for _ in range(self.weeks):
            self.step()
        return self.results()

    def results(self):
        return {
            "reuse_share_of_demand": self.reused / self.demanded,
            "reuse_share_of_supply": self.reused / self.released,
            "via_hub_share": self.reused_via_hub / self.reused if self.reused else 0.0,
            "km_per_reused_tonne": self.tonne_km / self.reused if self.reused else 0.0,
            "final_adoption": self.adoption,
        }
