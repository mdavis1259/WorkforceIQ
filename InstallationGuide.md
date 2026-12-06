# Requirements

## Python

Python 3.11 or later.

## Ollama

The AI Assistant requires Ollama and the Llama 3.2 model.
If Ollama is not running, the assistant falls back to a simpler keyword parser and still answers supported questions.

Install Ollama:

<https://ollama.com>

Pull the model:

```bash
ollama pull llama3.2
```

Verify installation:

```bash
ollama list
```

Expected output:

```text
llama3.2
```

---

# Installation

Clone the repository:

```bash
git clone <repository-url>
cd workforceiq
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Initialize the database:

```bash
python database/init_db.py
```

# Start the application:

```bash
python app.py
```

Open:

<http://localhost:5000/login>

Then, open [UserManual.md](./UserManual.md)  for instructions on how to run the program

# Testing
See [TestGuide.md](./TestGuide.md) for instructions on how to run the tests for WorkforceIQ. Only run these tests after cloning the repository and setting up the database.

# Navigating the Program
Once you have run
```bash
python app.py
```
and navigated to
<http://localhost:5000/login>

Go to [UserManual.md](./UserManual.md) for detailed instructions or read the **Application Workflow** section of [README.md](./README.md) for general information on the workflow one must follow while using WorkforceIQ
