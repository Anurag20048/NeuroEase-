"""Separate Windows process. Records real widget events only, never injects input."""
import tkinter as tk
root=tk.Tk()
root.title("Desktop input test | NeuroEase")
count=0
status=tk.StringVar(value="Point at the test button. Hold still or pinch.")
def hit():
    global count
    count+=1
    status.set(f"Left clicks received: {count}")
tk.Label(root,textvariable=status,font=("Segoe UI",13)).pack(padx=24,pady=20)
b=tk.Button(root,text="Test left or right click",command=hit,padx=40,pady=24)
b.pack(pady=12)
b.bind("<Button-3>",lambda e:status.set("Right click received"))
tk.Label(root,text="Click the field, then type with the on-screen keyboard").pack(padx=20)
tk.Entry(root,width=34,font=("Segoe UI",16)).pack(pady=20)
root.mainloop()
