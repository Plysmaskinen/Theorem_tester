import csv
import os
from itertools import combinations
from math import floor, sqrt
from collections import Counter
import pandas as pd
import matplotlib.pyplot as plt
import tkinter as tk
import time


# Cantor pairing, exhaustive generation of parameter pairs
def cantor_pair(o, g):
	return (o + g) * (o + g + 1) // 2 + g


def cantor_unpair(z):
	w = floor((sqrt(8 * z + 1) - 1) / 2)
	t = (w * (w + 1)) // 2
	g = z - t
	o = w - g
	return o, g


# sort Counters into tuples so they're hashable
def canonical_state(options, buffer, integer, goal):
	opt_state = tuple(sorted(Counter(options).items()))
	buf_state = tuple(sorted(Counter(buffer).items()))
	return opt_state, buf_state, integer, goal


# Return all combinations that sum to the target
def all_target_sums(arr, target):
	valid = []
	for r in range(1, len(arr) + 1):
		for combo in combinations(arr, r):
			if sum(combo) == target:
				valid.append(combo)
	return valid


# Recursive exploration
def explore(options, buffer, integer, goal, option_amt, group_size, seen, depth=0, max_depth=500):
	# State hashing to prevent repeats
	state = canonical_state(options, buffer, integer, goal)
	if state in seen:
		return goal, False
	seen.add(state)
	
	if depth > max_depth:
		return goal, False
	
	# Fill buffer with next integer group if needed
	while len(buffer) < group_size:
		buffer.extend([integer] * group_size)
		integer += 1
	
	# Fill options
	while len(options) < option_amt and buffer:
		options.append(buffer.pop(0))
	
	# Find all subsets summing to goal
	combos = all_target_sums(options, goal)
	if not combos:
		return goal, True
	
	max_goal = goal
	terminated = False
	for combo in combos:
		new_opts = options.copy()
		for n in combo:
			new_opts.remove(n)
		result, term = explore(new_opts.copy(), buffer.copy(), integer, goal + 1, option_amt, group_size, seen, depth+1, max_depth)
		max_goal = max(max_goal, result)
		terminated = terminated or term
	
	return max_goal, terminated


# Data utilities
RESULTS_FILE = "exploration_results.csv"


def save_result(o, g, goal, terminated):
	exists = os.path.exists(RESULTS_FILE)
	with open(RESULTS_FILE, "a", newline="") as f:
		writer = csv.writer(f)
		if not exists:
			writer.writerow(["O", "G", "MaxGoal", "Terminated"])
		writer.writerow([o, g, goal, int(terminated)])


def load_results():
	if not os.path.exists(RESULTS_FILE):
		return pd.DataFrame(columns=["O", "G", "MaxGoal", "Terminated"])
	return pd.read_csv(RESULTS_FILE)


def plot_heatmap():
	df = load_results()
	if df.empty:
		print("No data yet.")
		return
	pivot = df.pivot_table(index="G", columns="O", values="MaxGoal", fill_value=0)
	fig, ax = plt.subplots(figsize=(8, 6))
	im = ax.imshow(pivot, cmap="magma", aspect="auto", origin="lower")
	ax.set_title("Termination depth by (O, G)")
	ax.set_xlabel("Option Amount (O)")
	ax.set_ylabel("Group Size (G)")
	plt.colorbar(im, label="Max Goal Reached", ax=ax)
	
	ax.set_xticks(range(len(pivot.columns)))
	ax.set_xticklabels(pivot.columns)
	ax.set_yticks(range(len(pivot.index)))
	ax.set_yticklabels(pivot.index)

	# Add labels to each cell
	for i in range(len(pivot.index)):
		for j in range(len(pivot.columns)):
			value = int(pivot.iloc[i, j])
			ax.text(j, i, f"{value if value > 0 else ""}", ha="center", va="center",
					 color="white" if value < pivot.values.max() / 2 else "black")
	
	def on_click(event):
		if event.inaxes != ax:
			return
		
		col = int(round(event.xdata))
		row = int(round(event.ydata))
		if 0 <= col < len(pivot.columns) and 0 <= row < len(pivot.index):
			O = pivot.columns[col]
			G = pivot.index[row]
			print(f"Clicked cell -> (O = {O}, G = {G})")
			visualize_process(O, G)
	
	fig.canvas.mpl_connect("button_press_event", on_click)
	plt.show()


def visualize_process(O, G):
	root = tk.Tk()
	root.title(f"Process Viewer: O={O}, G={G}")
	root.minsize(400, 300)
	
	label_goal = tk.Label(root, text="Goal:", font=("Arial", 14))
	label_buf = tk.Label(root, text="Buffer:", font=("Courier", 12))
	label_opts = tk.Label(root, text="Options:", font=("Courier", 12))
	label_status = tk.Label(root, text="", fg="blue", font=("Arial", 12))
	
	label_goal.pack(pady=5)
	label_buf.pack(pady=5)
	label_opts.pack(pady=5)
	label_status.pack(pady=10)
	
	running = tk.BooleanVar(value=False)

	def step_through():
		running.set(True)
		options, buffer, integer, goal = [], [], 1, 1
		step = 0
		max_steps = 300
		
		while running.get():
			while len(buffer) < G:
				buffer.extend([integer]*G)
				integer += 1
			while len(options) < O and buffer:
				options.append(buffer.pop(0))
			
			label_goal.config(text=f"Goal = {goal}")
			label_opts.config(text=f"Options = {options}")
			label_buf.config(text=f"Buffer = {buffer}")
			root.update()
			time.sleep(0.7)
			
			combos = all_target_sums(options, goal)
			if not combos:
				label_goal.config(text=f"Terminated at {goal}")
				return
			
			combo = combos[0]
			label_status.config(text=f"Found combo {combo} = {goal}", fg="blue")
			for n in combo:
				options.remove(n)
			goal += 1
			step += 1
			
			if step > max_steps:   # safety limit for non-termination
				label_goal.config(text=f"Likely non-terminating (stopped at {goal})", fg="red")
				return
	
	tk.Button(root, text="Start", command=step_through, width=10).pack(pady=10)
	tk.Button(root, text="Stop", command=lambda: running.set(False), width=10).pack(pady=5)
	
	root.mainloop()


# Experiment Driver
def run_exploration(start_index=0):
	index = start_index
	while True:
		o, g = cantor_unpair(index)
		index += 1
		
		# Skip zero
		if o < 1 or g < 1:
			continue
			
		# Skip if already recorded
		existing = load_results()
		if ((existing["O"] == o) & (existing["G"] == g)).any():
			continue
		
		print(f"\nExploring pair (O = {o}, G = {g})")
		seen = set()
		goal, terminated = explore([], [], 1, 1, o, g, seen)
		save_result(o, g, goal, terminated)
		
		status = "Terminated" if terminated else "Non-Terminating"
		print(f"Result: (O = {o}, G = {g}) -> MaxGoal = {goal} -> {status}")
		
		user = input("Press Enter for next pair, 'v' to view heatmap, or 'q' to quit: ")
		if user.lower().startswith("q"):
			break
		elif user.lower().startswith("v"):
			plot_heatmap()


# Run
if __name__ == "__main__":
	run_exploration()
	