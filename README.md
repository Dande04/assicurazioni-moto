# 🏍️ Moto Assicurazione 24/7 (Web App & Bot)

Web App online sempre attiva per calcolare la combinazione ottimale di **sospensione** e **riattivazione** per le assicurazioni di due moto:
- **KTM (Tuo)**
- **Yamaha (Tuo Babbo)**

Ottimizza la durata attiva durante la bella stagione (primavera/estate) e applica con precisione:
1. **La nuova legge europea (D.Lgs. 184/2023)**: Massimo **10 mesi complessivi (304 giorni)** di stop per annualità assicurativa.
2. **Le regole Generali**: Minimo **30 giorni** di sospensione continuativa per ottenere la proroga della scadenza e preavviso obbligatorio di **10 giorni**.

---

## ☁️ Come metterla Online 24/7 GRATIS (In 2 minuti con GitHub + Render)

Con questo metodo la tua applicazione sarà **raggiungibile via internet da qualsiasi smartphone, tablet o computer**, senza bisogno di tenere il PC acceso e senza blocchi di Telegram!

### 1. Carica i file su GitHub
1. Vai su [GitHub.com](https://github.com) e accedi (o registrati gratis).
2. Clicca su **New repository** (in alto a destra), dalle un nome (es. `moto-assicurazione`) e clicca su **Create repository**.
3. Nella pagina che si apre, clicca su **"uploading an existing file"** (oppure trascina i file).
4. Seleziona tutti i file di questa cartella (`app.py`, `database.py`, `optimizer.py`, `templates/`, `requirements.txt`, `render.yaml`, `Procfile`, `Dockerfile`) e trascinali dentro la finestra di GitHub.
5. Clicca sul pulsante verde in basso **"Commit changes"**.

### 2. Attiva il servizio gratuito su Render.com
1. Vai su [Render.com](https://render.com) e clicca su **Sign Up** (puoi cliccare su *"Sign up with GitHub"* per accedere in 1 secondo).
2. Nella dashboard, clicca sul pulsante in alto a destra **"New +"** e seleziona **"Web Service"**.
3. Clicca su **"Build and deploy from a Git repository"** e seleziona la repository `moto-assicurazione` appena creata su GitHub.
4. Nelle impostazioni automatiche:
   - **Name**: `moto-assicurazione`
   - **Language/Environment**: `Python 3`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `gunicorn app:app --bind 0.0.0.0:$PORT`
   - **Instance Type / Plan**: `Free` (0€ al mese, gratuito per sempre)
5. Clicca su **"Deploy Web Service"** in fondo alla pagina!

🎉 **FATTO!**
Dopo circa 1-2 minuti, Render ti mostrerà il tuo link personale (es. `https://moto-assicurazione-xxxx.onrender.com`).

---

## 📱 Come usarla dallo Smartphone come una vera App

1. Apri il link che ti ha dato Render con **Safari (su iPhone)** o **Chrome (su Android)**.
2. Clicca sulle opzioni del browser:
   - Su **iPhone**: premi il tasto Condividi (il quadratino con la freccia in su) ➔ **"Aggiungi a schermata Home"**.
   - Su **Android**: premi i 3 puntini in alto a destra ➔ **"Aggiungi a schermata Home"** o **"Installa app"**.
3. Ora avrai l'icona con la moto direttamente sulla schermata principale del telefono, sempre attiva e consultabile in 1 tocco!

---

## 📊 I Tuoi Dati Attuali Già Precaricati

### 1. KTM (Tuo)
- **Data inizio polizza:** 05/09/2025
- **Primo stop effettuato:** 28/11/2025 ➔ 10/03/2026 (102 giorni usati)
- **Scadenza attuale prorogata:** 17/12/2026
- **Stato:** 🟢 Attiva
- **Stop residuo legale disponibile:** **202 giorni** (~6.6 mesi)

### 2. Yamaha (Babbo)
- **Data inizio polizza:** 01/07/2026
- **Scadenza attuale:** 01/07/2027
- **Stop già effettuati:** 0 giorni
- **Stato:** 🟢 Attiva
- **Stop residuo legale disponibile:** **304 giorni** (10 mesi pieni)

---

## 🎯 Strategia Ottimale Calcolata

- **Preavviso a Generali:** entro il **10 Novembre** (rispetta i 10 giorni di legge).
- **Finestra di stop invernale:** dal **20 Novembre** al **10 Marzo** (+110 giorni di copertura gratis guadagnati).
- **KTM:** nuova scadenza prorogata al **06/04/2027**!
- **Yamaha:** nuova scadenza prorogata al **19/10/2027**!
