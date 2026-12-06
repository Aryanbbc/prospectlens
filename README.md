# ProspectLens

ProspectLens is an open-source business discovery and lead intelligence platform designed to help freelancers and web development agencies discover local businesses that may need a website or improvements to their online presence.

---

## Architecture & Discovery Providers

### OpenStreetMap (Nominatim + Overpass)
ProspectLens uses OpenStreetMap (OSM) as its primary, provider-independent business discovery engine:
1. **Nominatim API**: Geocodes the target city (e.g., *Vijayawada, India*) into geographical coordinates and bounding boxes (`bbox`).
2. **Overpass API**: Queries OSM database elements (`node`, `way`, `relation`) within the bounding box matching specific business category tags.

### Supported Categories & OSM Tags
- `restaurant`: `amenity=restaurant`
- `cafe`: `amenity=cafe`
- `dentist`: `amenity=dentist`
- `gym`: `leisure=fitness_centre`
- `salon`: `shop=hairdresser`
- `hotel`: `tourism=hotel`
- `pharmacy`: `amenity=pharmacy`
- `supermarket`: `shop=supermarket`

### Website Status Classification
To adhere strictly to data accuracy principles:
- **`Website listed`**: Present when an OSM element explicitly contains a website tag (`website`, `contact:website`, or `url`).
- **`No website listed`**: Assigned when the OSM record has no website field. **Note:** ProspectLens never falsely claims a business has no website; it strictly indicates the absence of a listing in OSM data.
- **`Unknown`**: Default fallback state.

### OSM Attribution & Usage Policies
- **Attribution**: When displaying results, proper attribution to © OpenStreetMap contributors must be maintained.
- **Rate Limits & Politeness**: ProspectLens sends a clear, descriptive `User-Agent` header (`ProspectLens/0.1.0 (contact@prospectlens.org)`), implements request timeouts, and caches geocoding results to prevent redundant queries against public Overpass and Nominatim servers.

---

## Environment Variables

Configure the backend using a `.env` file inside `apps/api/`:
- `PROJECT_NAME`: ProspectLens
- `ENVIRONMENT`: development / production
- `DATABASE_URL`: SQLite database path (`sqlite:///./prospectlens.db`) or PostgreSQL connection URL.

---

## How to Run & Test

### Backend (FastAPI)
1. Install dependencies:
   ```bash
   cd apps/api
   pip install -r requirements.txt
   ```
2. Run the development server:
   ```bash
   uvicorn app.main:app --reload --port 8000
   ```
3. Test search endpoint:
   ```bash
   curl "http://localhost:8000/api/v1/discovery/search?city=Vijayawada&category=cafe&limit=10"
   ```

### Running Tests
Execute the automated test suite with pytest:
```bash
cd apps/api
python3 -m pytest -v
```
