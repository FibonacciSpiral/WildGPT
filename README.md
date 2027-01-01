
# 🐾 WildGPT

WildGPT is a desktop chat interface for talking to open large language models, specifically models on Featherless AI.

It’s written in **Python** with **PyQt5**, built for speed, practicality, and aesthetics.

Unlike ChatGPT, WildGPT doesn't impose its own strict guardrails. The restrictions depend on which model you select, allowing adults a more unrestricted experience.

Use the model picker to pick the perfect agent. If you want uncensored models, search for `uncensored` or `abliterated` in the model name.

---

## ✨ What Makes It Cool

- Select from an array of open LLMs straight from the app.
- Create personalities to define how your AI should behave — poetic, sarcastic, stoic, flirty, teacherly, whatever you like.
- Scrollable, fluid chat bubbles that resize to the text.
- No frozen windows, no weird lag — the app handles background requests gracefully.
- No server-side nonsense. It’s all local logic with API calls to the model host.

---

## 🧩 The Interface

<img src="Dependencies/overview.png" alt="overview" width="1000"/>

Each message bubble adapts to its text length and supports scrolling inside long replies.
The layout is fully dynamic — it feels natural, not boxed-in.

---

## ⚙️ How to Run It

You'll need:

- **Python 3.10+**
- **Git**
- A **Featherless AI API key**

### 1. Clone the Repository

``` 
git clone https://github.com/FibonacciSpiral/WildGPT.git
cd WildGPT
```

### 2. Configure Your API Key

Visit [Featherless AI](https://featherless.ai/) and select a plan. I recommend the pay-as-you-go plan for trying out WildGPT.

Create a file named `.env` in the root of the repository with the following contents:

```dotenv
API_TOKEN=your_api_key_here
```
Look at the root of the repository! I put a file named .env_example there so you can see how it needs to be. Copy that file, rename it to just .env. Then add your API key.

Keep your API key private and do not commit your `.env` file to Git.

### 3. Create and Activate a Virtual Environment

**Windows (PowerShell):**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**Linux/macOS:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

> On Debian/Ubuntu, if virtual environment creation fails because `venv` or `ensurepip` is missing, run `sudo apt install python3-venv` and try again.

### 4. Install Dependencies

With the virtual environment activated, run:

```
python -m pip install -r requirements.txt
```

### 5. Launch WildGPT

```
python main.py
```

Remember to activate your virtual environment each time you open a new terminal before running WildGPT.

I recommend using VSCode to launch. I included a launch configuration that makes it extra easy. Just make sure you install the Python extension recommended by microsoft. I did not need any other extension.

---

## 🛠️ Building

From the repository root, with the virtual environment activated and dependencies installed, run:

```
python build_wildgpt/build_wildgpt.py
```

PyInstaller builds for the operating system it runs on. You must build separately on Windows, Linux, and macOS.

The resulting executable is written to `Build/dist/WildGPT`.

Make sure your `.env` file is placed alongside the generated executable and contains your valid Featherless AI API token.
