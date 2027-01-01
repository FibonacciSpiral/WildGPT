# 🐾 WildGPT

WildGPT is a desktop chat interface for talking to open large language models, specifically models on Featherless AI. 
It’s written in **Python** with **PyQt5**, built for speed, practicality, and aesthetic.

Unlike ChatGPT, WildGPT doesn't have strict guardrails. It does depend on which model you select, but the guardrails are far less than on OpenAI, allowing adults a more free experience.

Use the model picker to pick the perfect agent. If you want uncensored models, search for uncensored or abliterated in the model name.

---

## ✨ What Makes It Cool
-  Select from an array of open LLMs straight from the app.  
-  Create personalities to define how your AI should behave — poetic, sarcastic, stoic, flirty, teacherly, whatever you like.  
-  Scrollable, fluid chat bubbles that resize to the text.  
-  No frozen windows, no weird lag — the app handles background requests gracefully.  
-  No server-side nonsense. It’s all local logic with API calls to the model host.  

---

## 🧩 The Interface
<img src="Dependencies/overview.png" alt="overview" width="1000"/>

Each message bubble adapts to its text length and supports scrolling inside long replies.  
The layout is fully dynamic — it feels natural, not boxed-in.

---

## ⚙️ How to Run It
You’ll need **Python 3.10+** and at a minimum 1 featherless API key. Its pretty easy to get! Just go on there and pick a plan. I recommend the pay as you go plan. Give it 5 dollars so you can try out WildGPT. Create a .env file at the root of the repo. Specify the variable API_TOKEN and assign your key to that. 

Setup your repo like this:

```bash
git clone https://github.com/FibonacciSpiral/WildGPT.git
cd WildGPT
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py

```
- Windows: use python instead of python3, and activate with .venv\Scripts\Activate.ps1 in PowerShell.
- Debian/Ubuntu: if environment creation fails because venv or ensurepip is missing, run sudo apt install python3-venv, then retry.
- Each time you open a new terminal, activate the environment before running the app.

## 🛠️ Building

From the repository root, with the virtual environment active and dependencies installed, run:

```bash
python3 build_wildgpt/build_wildgpt.py
```

PyInstaller builds for the operating system it runs on; build separately on Linux, Windows, and macOS. The Linux executable is written to `Build/dist/WildGPT`.

On Windows, use `python` instead of `python3`.

Keep in mind also that the .env file must be alongside the executable created. Your valid API token must be in there.
