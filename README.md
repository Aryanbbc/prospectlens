# ProspectLens

**Project Status: Active Development (Alpha)**

ProspectLens is an open-source business discovery and lead intelligence platform designed to help freelancers and web development agencies discover local businesses that may need a website or improvements to their online presence.

*Note: This application is under active development. Features, APIs, and interfaces are subject to change and are not considered production-ready.*

---

## Architecture & Discovery Providers

### OpenStreetMap (Nominatim + Overpass)
ProspectLens uses OpenStreetMap (OSM) as its primary, provider-independent business discovery engine:
1. **Nominatim API**: Geocodes the target city (e.g., *Vijayawada, India*) into geographical coordinates and bounding boxes (`bbox`).
2. **Overpass API (`overpass.ch`)**: Queries OSM database elements (`node`, `way`, `relation`) within the bounding box matching specific business category tags.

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
- **`Website listed`**: Present when an OSM element explicitly contains a website tag (`website`, `contact:website`).
- **`No website listed`**: Assigned when the OSM record has no website field. **Note:** ProspectLens strictly indicates the absence of a listing in OSM data without making false assumptions.
- **`Unknown`**: Default fallback state.

### OSM Attribution & Usage Policies
ProspectLens utilizes OpenStreetMap (OSM) data and services. Compliance with the following policies is essential:
- **Attribution**: All use of OSM data must be attributed to © OpenStreetMap contributors.
- **User-Agent**: Requests to Nominatim and Overpass APIs must identify the application via a descriptive `User-Agent` header.
- **Caching & Throttling**: Implement robust caching of API results to minimize redundant requests, and strictly adhere to OSM's request rate limits (e.g., 1 request per second for Nominatim).

---

## Lead Management System Architecture

ProspectLens includes a robust backend lead management system that allows users to explicitly save discovered businesses as qualified leads and manage them across a sales pipeline.

### Core Principles
1. **Explicit Saving**: Businesses are only saved as leads when explicitly requested by the user. Discovery search results are never auto-saved.
2. **Deduplication**: Businesses are stored uniquely by `source + osm_id` (preserving exact element types like `node/123`, `way/123`, `relation/123`). Duplicate lead attempts for the same business return HTTP 409 Conflict.
3. **Pipeline Stages (Lead Statuses)**:
   - `new`: Newly saved lead awaiting outreach.
   - `contacted`: Initial outreach has been made.
   - `interested`: Business expressed interest.
   - `converted`: Successfully converted into a client / project.
   - `not_interested`: Lead declined or unresponsive.

---

## Website Intelligence

The website intelligence module performs a targeted technical audit of a lead's website homepage.

### Capabilities
- **Technical Metrics**: Reachability, HTTP status, response time, and HTTPS/TLS status.
- **SEO & Content**: Page title and meta description analysis.
- **Accessibility & Structure**: Viewport tag detection, telephone/email link counting, and image analysis (total count/alt text presence).
- **History**: Historical audit records are preserved for each lead, viewable through the frontend.

### Important Notes
- **Scope**: Audits are performed only on the homepage. The system does not crawl the entire website.
- **Requirements**: Auditing is available only for leads where a website URL is listed in the business record.
- **Data Accuracy**: "No website listed" indicates the absence of a website tag in OpenStreetMap data and is not proof the business has no web presence.

---

## API Endpoints

### Discovery
- **`GET /api/v1/discovery/search`**
  - Query Parameters: `city` (string), `category` (string), `limit` (integer, optional)
  - Description: Discovers businesses in a city matching a category via Overpass.

### Lead Management
- **`POST /api/v1/leads`**
  - Description: Save a discovered business as a lead.
- **`GET /api/v1/leads`**
  - Query Parameters: `status` (string, optional), `skip` (int), `limit` (int)
  - Description: List all saved leads with optional status filtering.
- **`GET /api/v1/leads/{lead_id}`**
  - Description: Retrieve an individual lead by ID.
- **`PATCH /api/v1/leads/{lead_id}`**
  - Description: Partially update lead status, notes, or follow-up date.
- **`DELETE /api/v1/leads/{lead_id}`**
  - Description: Delete a saved lead.

### Website Intelligence
- **`POST /api/v1/leads/{lead_id}/website-audits`**
  - Purpose: Trigger a technical audit for a saved lead's website.
- **`GET /api/v1/leads/{lead_id}/website-audits`**
  - Purpose: Retrieve historical audit records for a specific lead.
- **`GET /api/v1/website-audits/{audit_id}`**
  - Purpose: Retrieve details of a specific historical audit result.

---

## Example Requests & Responses

### 1. Save a Business as a Lead (`POST /api/v1/leads`)
**Request:**
```json
{
  "business": {
    "osm_id": "node/12345",
    "name": "Vijayawada Cafe",
    "category": "cafe",
    "city": "Vijayawada",
    "source": "openstreetmap",
    "website_status": "No website listed"
  },
  "status": "new",
  "notes": "Needs a mobile-responsive landing page."
}
```

### 2. Run a Website Audit (`POST /api/v1/leads/{lead_id}/website-audits`)
**Request:**
```bash
curl -X POST http://localhost:8000/api/v1/leads/1/website-audits
```
**Response (HTTP 201 Created - Illustrative):**
```json
{
  "id": 101,
  "lead_id": 1,
  "requested_url": "https://vijayawadacafe.example.com",
  "status": "completed",
  "is_reachable": true,
  "http_status": 200,
  "response_time_ms": 150.5,
  "is_https": true,
  "page_title": "Home | Vijayawada Cafe",
  "created_at": "2026-04-01T10:00:00Z"
}
```

---

## Environment Variables

Configure the backend using a `.env` file inside `apps/api/` (refer to `.env.example`):
- `PROJECT_NAME`: ProspectLens
- `ENVIRONMENT`: development / production
- `DATABASE_URL`: SQLite database path (`sqlite:///./prospectlens.db`) or PostgreSQL URL.
- `OVERPASS_URL`: `https://api.overpass.ch/v1/interpreter`
- `OVERPASS_API_KEY`: Optional Overpass API key (`X-API-Key` header)
- `NOMINATIM_URL`: `https://nominatim.openstreetmap.org/search`

---

## Technology Stack
- **Backend**: FastAPI (Python)
- **Frontend**: Next.js (TypeScript)
- **Database**: SQLite / PostgreSQL (via SQLAlchemy)
- **Business Discovery**: OpenStreetMap (Nominatim/Overpass)
- **Security**: Transport protections including SSRF prevention, DNS pinning, and redirect restrictions.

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
Execute the complete automated test suite with pytest:
```bash
cd apps/api
python3 -m pytest -v
```

---

## Planned / Future Development
- Advanced lead filtering and segmentation.
- User authentication and multi-user team support.
- Automated email outreach integration.
- CRM synchronization capabilities.
- Advanced website performance benchmarking.
