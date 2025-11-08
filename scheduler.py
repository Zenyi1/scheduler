

import json
import argparse
from datetime import datetime, timedelta
from typing import List, Dict, Optional
from dataclasses import dataclass

# using dataclasses because they're clean and make the code self-documenting
@dataclass
class ScheduleEntry:
    """represents a single shift in the final schedule"""
    user: str
    start_at: datetime
    end_at: datetime
    
    def to_dict(self) -> Dict:
        """output format you guys want """
        return {
            "user": self.user,
            "start_at": self.start_at.isoformat().replace('+00:00', 'Z'),
            "end_at": self.end_at.isoformat().replace('+00:00', 'Z')
        }
    
    def overlaps_with(self, other: 'ScheduleEntry') -> bool:
        """check if two entries overlap, useful for override logic"""
        return not (self.end_at <= other.start_at or self.start_at >= other.end_at)
    
    def truncate(self, from_time: datetime, until_time: datetime) -> Optional['ScheduleEntry']:
        """
        trim an entry to fit within the requested time, it returns None if the entry is completely outside the range
        """
        # if entry is completely outside our window, bail
        if self.end_at <= from_time or self.start_at >= until_time:
            return None
        
        # clip the start and end to our boundaries
        new_start = max(self.start_at, from_time)
        new_end = min(self.end_at, until_time)
        
        return ScheduleEntry(self.user, new_start, new_end)


class ScheduleRenderer:
    """
    the main engine that figures out who is on call and
    handles the rotation logic and applies overrides correctly
    """
    
    def __init__(self, schedule: Dict, overrides: List[Dict]):
        self.users = schedule["users"]
        self.handover_start = self._parse_time(schedule["handover_start_at"])
        self.handover_interval = timedelta(days=schedule["handover_interval_days"])
        
        # parse and sort overrides by start time - makes merging easier later
        self.overrides = sorted(
            [self._parse_override(o) for o in overrides], #come back to this
            key=lambda x: x.start_at
        )
    
    def _parse_time(self, time_str: str) -> datetime:
        """parse timestamps"""
        return datetime.fromisoformat(time_str.replace('Z', '+00:00'))
    
    def _parse_override(self, override_dict: Dict) -> ScheduleEntry:
        """convert override json to internal format"""
        return ScheduleEntry(
            user=override_dict["user"],
            start_at=self._parse_time(override_dict["start_at"]),
            end_at=self._parse_time(override_dict["end_at"])
        )
    
    def _get_user_at_time(self, time: datetime) -> str:
        """
        figure out who should be on call at a specific time based on rotation this is the core rotation logic, pretty straightforward math
        """
        # how much time has passed since the first handover
        elapsed = time - self.handover_start
        
        # which rotation cycle are we in -> needed to calculate whose turn it is below
        cycle_number = int(elapsed / self.handover_interval)
        
        # which user's turn is it ( I wrap around using modulo)
        user_index = cycle_number % len(self.users)
        
        return self.users[user_index]
    
    def _generate_base_schedule(self, from_time: datetime, until_time: datetime) -> List[ScheduleEntry]:
        """
        create the baseline schedule without any overrides just pure rotation based on handover rules
        """
        entries = []
        current_time = from_time
        
        #back up to the start of the current shift so we know who's on call when the window begins
        if from_time > self.handover_start:
            elapsed = from_time - self.handover_start
            shifts_elapsed = int(elapsed / self.handover_interval)
            current_time = self.handover_start + (shifts_elapsed * self.handover_interval)
        else:
            # if before schedule starts, begin at handover
            current_time = self.handover_start
        
        # keep generating shifts until cover the entire time window
        while current_time < until_time:
            user = self._get_user_at_time(current_time)
            shift_end = current_time + self.handover_interval
            
            # create an entry for this shift
            entry = ScheduleEntry(user, current_time, shift_end)
            
            # truncate to our window and add if it's still valid
            truncated = entry.truncate(from_time, until_time)
            if truncated:
                entries.append(truncated)
            
            current_time = shift_end
        
        return entries
    
    def _apply_overrides(self, base_entries: List[ScheduleEntry]) -> List[ScheduleEntry]:
        """
        merge overrides into the base schedule an override can split an existing entry into multiple pieces
        """
        if not self.overrides:
            return base_entries
        
        final_entries = []
        
        for base_entry in base_entries:
            # find all overrides that affect this base entry
            relevant_overrides = [
                o for o in self.overrides 
                if o.overlaps_with(base_entry)
            ]
            
            if not relevant_overrides:
                # no overrides affecting this entry, keep it as-is
                final_entries.append(base_entry)
                continue
            
            # we need to split this entry around the override(s)
            current_time = base_entry.start_at
            
            for override in relevant_overrides:
                # if there's a gap before the override, the base user still covers it
                if current_time < override.start_at:
                    final_entries.append(ScheduleEntry(
                        base_entry.user,
                        current_time,
                        override.start_at
                    ))
                
                # add the override period
                override_entry = ScheduleEntry(
                    override.user,
                    max(override.start_at, base_entry.start_at),
                    min(override.end_at, base_entry.end_at)
                )
                final_entries.append(override_entry)
                
                # move our cursor forward
                current_time = override.end_at
            
            # handle any remaining time after the last override
            if current_time < base_entry.end_at:
                final_entries.append(ScheduleEntry(
                    base_entry.user,
                    current_time,
                    base_entry.end_at
                ))
        
        return final_entries
    
    def render(self, from_time: datetime, until_time: datetime) -> List[Dict]:
        """
        main
        """
        # step 1: generate the base rotation schedule
        base_schedule = self._generate_base_schedule(from_time, until_time)
        
        # step 2: apply overrides to split/modify the base schedule
        final_schedule = self._apply_overrides(base_schedule)
        
        # step 3: convert to output format
        return [entry.to_dict() for entry in final_schedule]



def visualize_schedule(entries: List[Dict]):
    """
    print the schedule in terminal, this only works for alice,bob, charlie as its hardcoded for them 
    """
    if not entries:
        print("no schedule entries to display")
        return
    
    
    
    total_hours = 0
    user_hours = {}
    
    for i, entry in enumerate(entries, 1):
        user = entry['user']
        start = datetime.fromisoformat(entry['start_at'].replace('Z', '+00:00'))
        end = datetime.fromisoformat(entry['end_at'].replace('Z', '+00:00'))
        duration = (end - start).total_seconds() / 3600  #hour
        
        # track stats for summary
        total_hours += duration
        user_hours[user] = user_hours.get(user, 0) + duration
        
        print(f"{i:2}. {user:8} | "
              f"{start.strftime('%a %d %b, %I:%M%p')} → "
              f"{end.strftime('%a %d %b, %I:%M%p')} "
              f"({duration:.1f}h)")
    
    
    print(f"total coverage: {total_hours:.1f} hours")
    print("\nbreakdown:")
    for user, hours in sorted(user_hours.items()):
        percentage = (hours / total_hours * 100) if total_hours > 0 else 0
        bar = "█" * int(percentage / 2)  # to visualize in the terminal (would have used matplotlib but made it slower and dint want to impact output)
        print(f"  {user:8}: {hours:5.1f}h ({percentage:5.1f}%) {bar}")
    print()


def main():
    parser = argparse.ArgumentParser(
        description='render schedules with override',
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument('--schedule', required=True, help='path to schedule json file')
    parser.add_argument('--overrides', required=True, help='path to overrides json file')
    parser.add_argument('--from', dest='from_time', required=True, 
                       help='start time')
    parser.add_argument('--until', required=True, 
                       help='end time')
    parser.add_argument('--visualize', action='store_true',
                       help='show a pretty terminal visualization BONUS)')
    
    args = parser.parse_args()
    
    try:
        with open(args.schedule, 'r') as f:
            schedule = json.load(f)
        
        with open(args.overrides, 'r') as f:
            overrides = json.load(f)
        
        #get time range
        from_time = datetime.fromisoformat(args.from_time.replace('Z', '+00:00'))
        until_time = datetime.fromisoformat(args.until.replace('Z', '+00:00'))
        
       
        renderer = ScheduleRenderer(schedule, overrides)
        result = renderer.render(from_time, until_time)
        
        
        print(json.dumps(result, indent=2))
        
        if args.visualize:
            visualize_schedule(result)
        
    except FileNotFoundError as e:
        print(f"error: could not find file - {e}", file=__import__('sys').stderr)
        return 1
    except json.JSONDecodeError as e:
        print(f"error: invalid json - {e}", file=__import__('sys').stderr)
        return 1
    except KeyError as e:
        print(f"error: missing required field in json - {e}", file=__import__('sys').stderr)
        return 1
    except Exception as e:
        print(f"error: {e}", file=__import__('sys').stderr)
        return 1
    
    return 0


if __name__ == "__main__":
    exit(main())