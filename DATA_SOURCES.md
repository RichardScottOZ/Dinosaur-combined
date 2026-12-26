# Data Sources Documentation

Overview of the live paleontology APIs and local archive adapters supported by `dinosaur_combined`.

---

## 1. The Paleobiology Database (PBDB) — Live API + Local JSON

- **Code:** `pbdb`
- **Website:** https://paleobiodb.org/
- **API Endpoints (v1.2, open / no API key):**
  - Taxa: `https://paleobiodb.org/data1.2/taxa/list.json?base_name=Dinosauria^Aves&rank=species&show=class,app,ecospace,ref&vocab=pbdb`
  - Occurrences: `https://paleobiodb.org/data1.2/occs/list.json?base_name=Dinosauria^Aves&show=class,coords,strat,loc,ref&vocab=pbdb`
- **Notes:**
  - Uses `Dinosauria^Aves` to exclude extant birds when querying non-avian dinosaurs.
  - `PBDBFetcher.fetch_all_clades()` queries `Theropoda^Aves`, `Sauropodomorpha`, and `Ornithischia` separately so every record carries an accurate phylogenetic clade label even when PBDB sets `order = NO_ORDER_SPECIFIED`.
  - Handles both live PBDB v1.2 fields (`accepted_name`, `early_interval`, `firstapp_max_ma`/`lastapp_min_ma`, string `lat`/`lng`) and simplified local JSON exports (`examples/pbdb_sample.json`).

---

## 2. GBIF Fossil Specimens — Live API + Local JSON

- **Code:** `gbif`
- **Website:** https://www.gbif.org/
- **API Endpoints (v1, open / no API key):**
  - Taxon match: `https://api.gbif.org/v1/species/match`
  - Occurrences: `https://api.gbif.org/v1/occurrence/search?basisOfRecord=FOSSIL_SPECIMEN`
- **Notes:**
  - Aggregates digitized paleontology collections from major natural history museums including AMNH, Yale Peabody Museum (YPM), Smithsonian (USNM), Natural History Museum London (NHMUK), and Cincinnati Museum Center (CMC).
  - Maps `institutionCode`, `collectionCode`, `catalogNumber`, `typeStatus`, coordinates, formations, and media URLs into `MuseumCollection`, `GeographicLocation`, and `images`.

---

## 3. American Museum of Natural History (AMNH) — Local JSON

- **Code:** `amnh`
- **Website:** https://www.amnh.org/research/paleontology/collections/
- **Sample:** `examples/amnh_sample.json`
- **Fields:** `specimen_id`, `catalog_number`, `genus`, `species`, `order`, `family`, `collection`, `type_status`, `country`, `state_province`, `locality`, `images`.

---

## 4. DinoData — Local JSON

- **Code:** `dinodata`
- **Sample:** `examples/dinodata_sample.json`
- **Fields:** `id`, `genus`, `species`, `common_name`, `order`, `family`, `clade`, `period`, `country`, `formation`, `length_m`, `height_m`, `weight_kg`, `diet`, `locomotion`, `discovery_year`, `discoverer`, `etymology`, `description`.

---

## 5. Natural History Museum London (Dino Directory) — Local JSON

- **Code:** `nhm`
- **Website:** https://www.nhm.ac.uk/discover/dino-directory.html
- **Fields:** `id`, `genus`, `species`, `common_name`, `order`, `family`, `period`, `country`, `description`, `images`, `url`.

---

## 6. DinoAnimals Complete Database — Local JSON

- **Code:** `dinoanimals`
- **Fields:** `id`, `genus`, `species`, `order`, `family`, `period`, `length`, `weight`, `diet`, `valid`, `accepted_name`.
