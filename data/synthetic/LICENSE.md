# Licence of the generated datasets

The generated datasets in this folder are fully synthetic: no row describes a real person.

They are built from openly licensed inputs, and some outputs are derived databases of those inputs:

| Input | Licence | Effect on the generated data |
|---|---|---|
| OpenStreetMap health facilities | ODbL 1.0 | `facilities.csv` and the `facility_id` field are derived from OpenStreetMap. Release the generated database under the **Open Database License (ODbL) 1.0** and credit "© OpenStreetMap contributors". |
| WorldPop 2020 population grid | CC BY 4.0 | Cell populations and sampled locations are derived from it. Attribute WorldPop and state that it was aggregated to H3 cells and rescaled to the 2022 census. |
| NASA POWER daily weather | CC BY 4.0 (NASA POWER terms) | Weather drives the transmission model. Attribute "NASA Langley Research Center POWER Project". |
| HDX/OCHA city corporation boundaries (BBS) | CC BY-IGO 3.0 | Used to place cells. Attribute OCHA/BBS. |
| OpenDengue v1.3 | CC BY 4.0 | National monthly shape for calibration. Cite Clarke et al. 2024. |
| DGHS annual totals and dashboard | No licence stated | Used as calibration targets only; cite DGHS. |

The code is under the repository licence (MIT, see `LICENSE`). Full attribution lines are in
the repository `README.md`, section "Data sources and licences".
