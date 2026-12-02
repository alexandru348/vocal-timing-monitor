# Asistentul de ritm vocal 0.2.69

Prerelease Max for Live pentru Ableton Live 12. Asistentul oferă feedback vizual în timpul înregistrării, un rezumat al intrărilor devreme și târziu după înregistrare și acces la măsurile evidențiate în Arrangement. Butoanele de buclă arată dacă bucla este activată și permit oprirea ei în timpul redării.

[Descarcă dispozitivul AMXD](https://github.com/alexandru348/vocal-timing-monitor/releases/download/assistant-v0.2.69/Vocal_Timing_Monitor_Asistent_Ritm_Vocal_Semnal_v0_2_69.amxd) · [Prerelease 0.2.52](https://github.com/alexandru348/vocal-timing-monitor/releases/tag/assistant-v0.2.52)

## Prima folosire

1. Încarcă dispozitivul pe o pistă de analiză vocală într-o copie a proiectului. Deschide **Surse și claritatea semnalului**, selectează **Intrare live**, alege reperul instrumental din proiect și calibrează întârzierea pe acel traseu.
2. Pentru feedback la înregistrare, activează **Urmăresc grila**. După oprire, poți folosi butoanele **Devreme** și **Târziu** pentru a ajunge la măsurile semnalate.
3. Pentru exercițiul ghidat, setează proiectul la **100 BPM**, apasă **Probă ritm** și urmărește cele patru repere vizuale. **Probă frază** urmărește începuturile de sunet timp de 12 secunde și le include în raportul local.
4. Pentru oprire automată, activează **Oprire auto**, pornește **REC** în Arrangement și apasă **Probă ritm**. Prima abatere vocală confirmată dincolo de toleranța de 100 ms și de marja de incertitudine de 35 ms poate opri înregistrarea. Cu **Oprire auto** pe OFF, înregistrarea poate continua până la finalul exercițiului. Opțiunea pornește pe OFF la reîncărcarea dispozitivului.

Oprirea ghidată se aplică în **Probă ritm**. Calitatea semnalului vocal și sunetul instrumental care ajunge în microfon influențează detectarea. Un semnal saturat poate întârzia sau împiedica oprirea.

## Verificări

- În Ableton Live 12 Suite pe Windows, cu proba controlată R2 și **Oprire auto** pe ON, un atac generat a fost confirmat la al doilea reper, cu 178,7 ms devreme. Pluginul a trimis o singură comandă, iar Live a confirmat oprirea redării și a înregistrării. În rularea OFF a probei controlate inițiale, Live a continuat înregistrarea după un atac de test confirmat.
- Dispozitivul public folosește intrarea audio configurată în proiect. Rezultatul controlat confirmă comanda către Ableton și confirmarea primită de la acesta. Detectarea repetabilă cu voce live în pachetul public rămâne de verificat.
- Reconstruiește pachetul cu `python assistant_clarity.py --guided-stop --live-coaching`. Pentru testele locale, instalează dependențele din `requirements-dev.txt` și rulează `python -m unittest discover -s tests`.
