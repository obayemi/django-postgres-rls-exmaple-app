# API Filtering Guide

This document describes all available filtering, searching, and ordering options for each API endpoint.

## General Information

All endpoints support three types of query operations:
- **Filtering**: Filter results based on field values
- **Searching**: Full-text search across multiple fields
- **Ordering**: Sort results by specific fields

### Query Parameter Syntax

```
GET /api/endpoint/?filter_param=value&search=query&ordering=field_name
```

Multiple filters can be combined:
```
GET /api/endpoint/?filter1=value1&filter2=value2&search=query
```

Descending order uses a minus sign prefix:
```
GET /api/endpoint/?ordering=-created_at
```

---

## User Endpoints (`/api/auth/users/`)

### Filters

| Parameter | Type | Description | Example |
|-----------|------|-------------|---------|
| `email` | string | Filter by email (case-insensitive contains) | `?email=john` |
| `first_name` | string | Filter by first name (case-insensitive contains) | `?first_name=john` |
| `last_name` | string | Filter by last name (case-insensitive contains) | `?last_name=doe` |
| `is_active` | boolean | Filter by active status | `?is_active=true` |
| `is_staff` | boolean | Filter by staff status | `?is_staff=true` |
| `is_superuser` | boolean | Filter by superuser status | `?is_superuser=false` |
| `date_joined_after` | datetime | Users joined after this date | `?date_joined_after=2024-01-01` |
| `date_joined_before` | datetime | Users joined before this date | `?date_joined_before=2024-12-31` |
| `search` | string | Search across email, first name, and last name | `?search=john` |

### Search Fields
- `email`
- `first_name`
- `last_name`

### Ordering Fields
- `email`
- `first_name`
- `last_name`
- `date_joined`
- `is_active`

**Default ordering**: `email`

### Examples

```bash
# Get all active users
GET /api/auth/users/?is_active=true

# Search for users by name or email
GET /api/auth/users/?search=john

# Get staff users joined in 2024
GET /api/auth/users/?is_staff=true&date_joined_after=2024-01-01&date_joined_before=2024-12-31

# Order by date joined (newest first)
GET /api/auth/users/?ordering=-date_joined
```

---

## Building Endpoints (`/api/buildings/`)

### Filters

| Parameter | Type | Description | Example |
|-----------|------|-------------|---------|
| `name` | string | Filter by name (case-insensitive contains) | `?name=tower` |
| `address` | string | Filter by address (case-insensitive contains) | `?address=main street` |
| `created_after` | datetime | Buildings created after this date | `?created_after=2024-01-01` |
| `created_before` | datetime | Buildings created before this date | `?created_before=2024-12-31` |
| `updated_after` | datetime | Buildings updated after this date | `?updated_after=2024-06-01` |
| `updated_before` | datetime | Buildings updated before this date | `?updated_before=2024-06-30` |
| `has_devices` | boolean | Filter buildings with/without devices | `?has_devices=true` |
| `min_devices` | integer | Minimum number of devices | `?min_devices=5` |
| `max_devices` | integer | Maximum number of devices | `?max_devices=20` |
| `search` | string | Search across name and address | `?search=tower` |

### Search Fields
- `name`
- `address`

### Ordering Fields
- `name`
- `created_at`
- `updated_at`

**Default ordering**: `name`

### Examples

```bash
# Get buildings with devices
GET /api/buildings/?has_devices=true

# Find buildings with 5-20 devices
GET /api/buildings/?min_devices=5&max_devices=20

# Search for buildings by name or address
GET /api/buildings/?search=tower

# Get recently updated buildings
GET /api/buildings/?updated_after=2024-10-01&ordering=-updated_at
```

---

## Device Endpoints (`/api/devices/`)

### Filters

| Parameter | Type | Description | Example |
|-----------|------|-------------|---------|
| `name` | string | Filter by name (case-insensitive contains) | `?name=sensor` |
| `device_type` | string | Filter by device type (case-insensitive contains) | `?device_type=thermostat` |
| `serial_number` | string | Filter by serial number (case-insensitive contains) | `?serial_number=SN123` |
| `building` | UUID | Filter by building ID | `?building=550e8400-e29b-41d4-a716-446655440000` |
| `building_name` | string | Filter by building name (case-insensitive contains) | `?building_name=tower` |
| `created_after` | datetime | Devices created after this date | `?created_after=2024-01-01` |
| `created_before` | datetime | Devices created before this date | `?created_before=2024-12-31` |
| `updated_after` | datetime | Devices updated after this date | `?updated_after=2024-06-01` |
| `updated_before` | datetime | Devices updated before this date | `?updated_before=2024-06-30` |
| `has_serial_number` | boolean | Filter devices with/without serial numbers | `?has_serial_number=true` |
| `search` | string | Search across name, device type, and serial number | `?search=sensor` |

### Search Fields
- `name`
- `device_type`
- `serial_number`

### Ordering Fields
- `name`
- `created_at`
- `updated_at`
- `building__name`

**Default ordering**: `building`, `name`

### Examples

```bash
# Get all thermostats
GET /api/devices/?device_type=thermostat

# Get devices in a specific building
GET /api/devices/?building=550e8400-e29b-41d4-a716-446655440000

# Find devices without serial numbers
GET /api/devices/?has_serial_number=false

# Search for devices by any field
GET /api/devices/?search=sensor

# Get devices ordered by building name
GET /api/devices/?ordering=building__name
```

---

## User-Building Endpoints (`/api/user-buildings/`)

### Filters

| Parameter | Type | Description | Example |
|-----------|------|-------------|---------|
| `user` | UUID | Filter by user ID | `?user=550e8400-e29b-41d4-a716-446655440000` |
| `user_email` | string | Filter by user email (case-insensitive contains) | `?user_email=john@example.com` |
| `building` | UUID | Filter by building ID | `?building=550e8400-e29b-41d4-a716-446655440000` |
| `building_name` | string | Filter by building name (case-insensitive contains) | `?building_name=tower` |
| `role` | string | Filter by role (case-insensitive contains) | `?role=admin` |
| `created_after` | datetime | Associations created after this date | `?created_after=2024-01-01` |
| `created_before` | datetime | Associations created before this date | `?created_before=2024-12-31` |
| `has_role` | boolean | Filter associations with/without roles | `?has_role=true` |
| `search` | string | Search across user email, building name, and role | `?search=admin` |

### Search Fields
- `user__email`
- `building__name`
- `role`

### Ordering Fields
- `created_at`
- `user__email`
- `building__name`
- `role`

**Default ordering**: `user`, `building`

### Examples

```bash
# Get all associations for a specific user
GET /api/user-buildings/?user=550e8400-e29b-41d4-a716-446655440000

# Find all admin roles
GET /api/user-buildings/?role=admin

# Get associations for a specific building
GET /api/user-buildings/?building_name=tower

# Find associations without assigned roles
GET /api/user-buildings/?has_role=false

# Search across all fields
GET /api/user-buildings/?search=john

# Order by creation date (newest first)
GET /api/user-buildings/?ordering=-created_at
```

---

## Advanced Filtering Examples

### Combining Multiple Filters

```bash
# Active staff users who joined in 2024
GET /api/auth/users/?is_active=true&is_staff=true&date_joined_after=2024-01-01

# Buildings in a specific location with 10+ devices
GET /api/buildings/?address=downtown&min_devices=10

# Thermostats in Tower building without serial numbers
GET /api/devices/?device_type=thermostat&building_name=tower&has_serial_number=false
```

### Combining Filters with Search and Ordering

```bash
# Search active users and order by join date
GET /api/auth/users/?is_active=true&search=john&ordering=-date_joined

# Search buildings with devices, ordered by name
GET /api/buildings/?has_devices=true&search=tower&ordering=name

# Find devices by type, search by name, order by building
GET /api/devices/?device_type=sensor&search=temperature&ordering=building__name
```

### Pagination

All list endpoints support pagination with these parameters:

- `page`: Page number (default: 1)
- `page_size`: Items per page (default: 100, configured in settings)

```bash
# Get second page of results
GET /api/buildings/?page=2

# Note: page_size is set globally in settings.py
```

---

## Response Format

All list responses include pagination information:

```json
{
    "count": 150,
    "next": "http://api.example.com/api/buildings/?page=2",
    "previous": null,
    "results": [
        {
            "id": "550e8400-e29b-41d4-a716-446655440000",
            "name": "Building Name",
            ...
        }
    ]
}
```

---

## Tips for Effective Filtering

1. **Use `search` for general queries**: The `search` parameter searches across multiple fields simultaneously.

2. **Combine filters for precision**: Use multiple filters together to narrow down results.

3. **Use date ranges**: Date filters support ISO 8601 format (YYYY-MM-DD or YYYY-MM-DDTHH:MM:SS).

4. **Sort your results**: Use `ordering` to sort results by relevant fields. Prefix with `-` for descending order.

5. **Check related objects**: Use filters like `building_name` instead of `building` ID when you know the name.

6. **Boolean filters**: Use `true`, `false`, `1`, or `0` for boolean filters.
