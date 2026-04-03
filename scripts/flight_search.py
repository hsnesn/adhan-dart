#!/usr/bin/env python3
"""
Flight search script using the fli library.
https://github.com/punitarani/fli

Usage:
    python flight_search.py <departure> <arrival> <date> [options]

Examples:
    python flight_search.py IST JFK 2026-06-15
    python flight_search.py IST LHR 2026-06-15 --class ECONOMY --stops NON_STOP --sort CHEAPEST
    python flight_search.py IST CDG 2026-06-15 --passengers 2 --time 6-22
"""

import argparse
import sys
from datetime import datetime


def parse_args():
    parser = argparse.ArgumentParser(
        description="Search for flights using fli (Google Flights)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("departure", help="Departure airport code (e.g. IST, JFK)")
    parser.add_argument("arrival", help="Arrival airport code (e.g. LHR, CDG)")
    parser.add_argument("date", help="Travel date in YYYY-MM-DD format")
    parser.add_argument(
        "--class",
        dest="seat_class",
        choices=["ECONOMY", "PREMIUM_ECONOMY", "BUSINESS", "FIRST"],
        default="ECONOMY",
        help="Cabin class (default: ECONOMY)",
    )
    parser.add_argument(
        "--stops",
        choices=["ANY", "NON_STOP", "ONE_STOP_OR_FEWER", "TWO_OR_FEWER_STOPS"],
        default="ANY",
        help="Maximum stops (default: ANY)",
    )
    parser.add_argument(
        "--sort",
        choices=["CHEAPEST", "DURATION", "DEPARTURE_TIME", "ARRIVAL_TIME"],
        default="CHEAPEST",
        help="Sort results by (default: CHEAPEST)",
    )
    parser.add_argument(
        "--passengers",
        type=int,
        default=1,
        help="Number of adult passengers (default: 1)",
    )
    parser.add_argument(
        "--time",
        metavar="HH-HH",
        help="Departure time window in 24h format (e.g. 6-22)",
    )
    parser.add_argument(
        "--airlines",
        nargs="+",
        metavar="IATA",
        help="Filter by airline IATA codes (e.g. TK BA LH)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=10,
        help="Maximum number of results to show (default: 10)",
    )
    return parser.parse_args()


def validate_date(date_str: str) -> str:
    try:
        dt = datetime.strptime(date_str, "%Y-%m-%d")
        if dt.date() < datetime.today().date():
            print(f"Warning: Date {date_str} is in the past.", file=sys.stderr)
        return date_str
    except ValueError:
        print(f"Error: Invalid date format '{date_str}'. Use YYYY-MM-DD.", file=sys.stderr)
        sys.exit(1)


def format_duration(minutes: int) -> str:
    hours = minutes // 60
    mins = minutes % 60
    return f"{hours}h {mins:02d}m"


def format_time(dt) -> str:
    if dt is None:
        return "N/A"
    if hasattr(dt, "strftime"):
        return dt.strftime("%H:%M")
    return str(dt)


def print_flight(index: int, flight) -> None:
    price = f"${flight.price}" if flight.price else "N/A"
    duration = format_duration(flight.duration) if flight.duration else "N/A"

    print(f"\n  [{index}] {price}  |  Duration: {duration}")

    if hasattr(flight, "legs") and flight.legs:
        for leg in flight.legs:
            airline = getattr(leg, "airline", "N/A")
            flight_num = getattr(leg, "flight_number", "")
            dep_time = format_time(getattr(leg, "departure_datetime", None))
            arr_time = format_time(getattr(leg, "arrival_datetime", None))
            dep_airport = getattr(leg, "departure_airport", "?")
            arr_airport = getattr(leg, "arrival_airport", "?")
            stops = getattr(leg, "stops", 0)
            stops_str = f"  ({stops} stop{'s' if stops != 1 else ''})" if stops else ""

            print(
                f"      {airline} {flight_num}  "
                f"{dep_airport} {dep_time} -> {arr_airport} {arr_time}{stops_str}"
            )
    else:
        dep = format_time(getattr(flight, "departure_datetime", None))
        arr = format_time(getattr(flight, "arrival_datetime", None))
        print(f"      {dep} -> {arr}")


def main():
    args = parse_args()
    date_str = validate_date(args.date)

    try:
        from fli.models import (
            Airport,
            FlightSearchFilters,
            FlightSegment,
            MaxStops,
            PassengerInfo,
            SeatType,
            SortBy,
        )
        from fli.search import SearchFlights
    except ImportError:
        print("Error: fli library not found. Install it with:", file=sys.stderr)
        print("  pip install flights", file=sys.stderr)
        sys.exit(1)

    # Resolve seat type
    seat_map = {
        "ECONOMY": SeatType.ECONOMY,
        "PREMIUM_ECONOMY": SeatType.PREMIUM_ECONOMY,
        "BUSINESS": SeatType.BUSINESS,
        "FIRST": SeatType.FIRST,
    }
    seat_type = seat_map[args.seat_class]

    # Resolve stops
    stops_map = {
        "ANY": MaxStops.ANY,
        "NON_STOP": MaxStops.NON_STOP,
        "ONE_STOP_OR_FEWER": MaxStops.ONE_STOP_OR_FEWER,
        "TWO_OR_FEWER_STOPS": MaxStops.TWO_OR_FEWER_STOPS,
    }
    max_stops = stops_map[args.stops]

    # Resolve sort
    sort_map = {
        "CHEAPEST": SortBy.CHEAPEST,
        "DURATION": SortBy.DURATION,
        "DEPARTURE_TIME": SortBy.DEPARTURE_TIME,
        "ARRIVAL_TIME": SortBy.ARRIVAL_TIME,
    }
    sort_by = sort_map[args.sort]

    # Resolve airports
    dep_code = args.departure.upper()
    arr_code = args.arrival.upper()

    try:
        dep_airport = Airport[dep_code]
    except KeyError:
        print(f"Error: Unknown departure airport code '{dep_code}'.", file=sys.stderr)
        print("Check https://github.com/punitarani/fli for supported airports.", file=sys.stderr)
        sys.exit(1)

    try:
        arr_airport = Airport[arr_code]
    except KeyError:
        print(f"Error: Unknown arrival airport code '{arr_code}'.", file=sys.stderr)
        print("Check https://github.com/punitarani/fli for supported airports.", file=sys.stderr)
        sys.exit(1)

    # Build segment
    segment = FlightSegment(
        departure_airport=[[dep_airport, 0]],
        arrival_airport=[[arr_airport, 0]],
        travel_date=date_str,
    )

    # Build filters
    filter_kwargs = {
        "passenger_info": PassengerInfo(adults=args.passengers),
        "flight_segments": [segment],
        "seat_type": seat_type,
        "sort_by": sort_by,
    }
    filter_kwargs["stops"] = max_stops

    filters = FlightSearchFilters(**filter_kwargs)

    # Search
    print(f"\nSearching flights: {dep_code} -> {arr_code} on {date_str}")
    print(f"  Class: {args.seat_class}  |  Stops: {args.stops}  |  Sort: {args.sort}  |  Passengers: {args.passengers}")
    print("-" * 60)

    try:
        search = SearchFlights()
        results = search.search(filters)
    except Exception as exc:
        print(f"Error during search: {exc}", file=sys.stderr)
        sys.exit(1)

    if not results:
        print("No flights found for the given criteria.")
        return

    total = len(results)
    shown = min(args.limit, total)
    print(f"Found {total} flight(s). Showing top {shown}:\n")

    for i, flight in enumerate(results[:shown], start=1):
        print_flight(i, flight)

    print()


if __name__ == "__main__":
    main()
