import sys
from os.path import dirname

import matplotlib.pyplot as plt

if dirname(dirname(__file__)) not in sys.path:
    sys.path.append(dirname(dirname(__file__)))

from core.relations import get_contrib_indices


class ChainPlotter:
    def __init__(self, 
        lvls: tuple[int, ...],
        # options
        diff_mode: bool = True,
        display_lines: set[int] | None = None,
        display_correct_line: bool = True,
        display_found_lines: bool = False,
        display_found_spots: bool = False,
        display_wrong_spots: bool = True,
    ) -> None:
        # figure properties
        fig, ax = plt.subplots()
        self.fig = fig
        self.ax = ax
        self.labels = [f"{o} line" for o in get_contrib_indices(lvls)]

        # chain properties
        self.lvls = lvls

        # fill in later
        self.chain_size = len(get_contrib_indices(lvls))
        self.chains = []
        self.wrong_chains = set()

        # display options
        self.display_lines = display_lines if display_lines else set(range(self.chain_size))
        self.diff_mode = diff_mode
        self.display_found_lines = display_found_lines
        self.display_found_spots = display_found_spots
        self.display_correct_line = display_correct_line
        self.display_wrong_spots = display_wrong_spots

    def specify_wrong_chains(self, chains: list[tuple[int, ...]]):
        self.wrong_chains.update(chains)
        self.reload()

    def add_chains(self, chains: list[tuple[int, ...]]):
        self.chains.extend(chains)
        self.chains = sorted(self.chains)
        self.reload()

    def __plot_found_spots(self):
        if not self.chains:
            return

        x = [chain[0] for chain in self.chains]

        for ii in range(self.chain_size - (1 if self.diff_mode else 0)):
            if ii not in self.display_lines:
                continue

            if not self.diff_mode:
                y = [chain[ii+1] for chain in self.chains]
            else:
                y = [chain[ii+1] - chain[ii] for chain in self.chains]

            self.ax.plot(x, y,
                'o', 
                marker_size=1, 
                markeredgewidth=2)

    def __plot_found_lines(self):
        if not self.chains:
            return

        x = [chain[0] for chain in self.chains]

        for ii in range(self.chain_size - (1 if self.diff_mode else 0)):
            if ii not in self.display_lines:
                continue

            if not self.diff_mode:
                y = [chain[ii+1] for chain in self.chains]
            else:
                y = [chain[ii+1] - chain[ii] for chain in self.chains]

            self.ax.plot(x, y,
                '-', 
                linewidth=0.5)

    def plot_found(self):
        if self.display_found_spots:
            self.__plot_found_spots()
        if self.display_found_lines:
            self.__plot_found_lines()

    def plot_correct(self):
        if not self.display_correct_line:
            return
        if not self.chains:
            return

        x  = []
        yy = [[] for _ in range(self.chain_size - (1 if self.diff_mode else 0))]
        for i, chain in enumerate(self.chains):
            if chain in self.wrong_chains:
                continue

            x.append(chain[0])
            for ii in range(len(yy)):
                if not self.diff_mode:
                    yy[ii].append(chain[ii])
                else:
                    yy[ii].append(chain[ii+1] - chain[ii])

        for ii in range(len(yy)):
            if ii not in self.display_lines:
                continue
            self.ax.plot(x, yy[ii],
                '--', 
                markersize=0.06,
                linewidth=1)

    def plot_wrong(self):
        if not self.display_wrong_spots:
            return
        if not self.wrong_chains or not self.chains:
            return

        x  = []
        yy = [[] for _ in range(self.chain_size - (1 if self.diff_mode else 0))]
        for i, chain in enumerate(self.chains):
            if chain not in self.wrong_chains:
                continue

            x.append(chain[0])
            for ii in range(len(yy)):
                if not self.diff_mode:
                    yy[ii].append(chain[ii])
                else:
                    yy[ii].append(chain[ii+1] - chain[ii])

        for ii in range(len(yy)):
            if ii not in self.display_lines:
                continue
            self.ax.plot(x, yy[ii],
                'o', 
                markersize=1, 
                markerfacecolor='none', 
                markeredgecolor='black', 
                markeredgewidth=2)

    def reload(self):
        self.ax.clear()
        self.plot_found()
        self.plot_correct()
        self.plot_wrong()

    def show(self):
        plt.show()

