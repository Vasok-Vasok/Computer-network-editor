import tkinter as tk
from app import NetworkTopologyApp


if __name__ == "__main__":
    root = tk.Tk()
    app = NetworkTopologyApp(root, "input")
    root.mainloop()