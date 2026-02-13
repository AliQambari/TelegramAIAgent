"""
Channel forwarding operations with scheduling support.
"""
import os

from infrastructure.persistence.channel_models import ChannelSchedule, get_db
from datetime import datetime, time
from apscheduler.triggers.cron import CronTrigger

# Global client reference (set from main.py)
client = None
scheduler = None
_FORWARDER_DEBUG = os.getenv("CHANNEL_FORWARDER_DEBUG", "0").strip().lower() in {"1", "true", "yes"}


def _debug(message: str) -> None:
    if _FORWARDER_DEBUG:
        print(message)

def clean_channel_name(name: str) -> str:
    """Remove @ from channel name."""
    return name.lstrip('@')

async def add_channel_schedule(channel: str, target_group: str, fetch_time: str, msg_limit: int = 5, keyword: str = None) -> str:
    """
    Add or update a channel forwarding schedule.
    
    Args:
        channel: Channel username (with or without @)
        target_group: Target group to forward messages to
        fetch_time: Time in HH:MM format (24-hour)
        msg_limit: Number of messages to fetch (1-10)
        keyword: Optional keyword filter (use + for multiple: word1+word2)
    """
    try:
        channel = clean_channel_name(channel)
        
        # Validate limit
        if msg_limit < 1 or msg_limit > 10:
            return "❌ Limit must be between 1 and 10"
        
        # Validate time format
        try:
            hour, minute = map(int, fetch_time.split(':'))
            if hour < 0 or hour > 23 or minute < 0 or minute > 59:
                raise ValueError()
        except:
            return "❌ Invalid time format. Use HH:MM (e.g., 08:00)"
        
        # Verify channel exists
        try:
            await client.get_entity(channel)
        except:
            return f"❌ Cannot find channel @{channel}"
        
        db = get_db()
        
        # Check if schedule exists
        existing = db.query(ChannelSchedule).filter_by(
            channel_name=channel,
            target_group=target_group
        ).first()
        
        if existing:
            # Update existing
            existing.fetch_time = fetch_time
            existing.msg_limit = msg_limit
            existing.keyword = keyword
            existing.is_active = True
            db.commit()
            db.close()
            
            # Reschedule job
            _schedule_channel_job(existing)
            
            kw_note = f" (keyword: {keyword})" if keyword else ""
            return f"✅ Updated @{channel} - {fetch_time} ({msg_limit} msgs){kw_note}"
        else:
            # Create new
            schedule = ChannelSchedule(
                channel_name=channel,
                target_group=target_group,
                fetch_time=fetch_time,
                msg_limit=msg_limit,
                keyword=keyword,
                last_msg_id=0,
                is_active=True
            )
            db.add(schedule)
            db.commit()
            
            # Schedule job
            _schedule_channel_job(schedule)
            
            db.close()
            
            kw_note = f" (keyword: {keyword})" if keyword else ""
            return f"✅ Added @{channel} at {fetch_time} ({msg_limit} msgs){kw_note}"
    
    except Exception as e:
        return f"❌ Error: {str(e)}"

async def list_channel_schedules(target_group: str) -> str:
    """List all channel schedules for a target group."""
    try:
        db = get_db()
        schedules = db.query(ChannelSchedule).filter_by(target_group=target_group).all()
        db.close()
        
        if not schedules:
            return "No channel schedules configured.\n\nUse add_channel_schedule to create one."
        
        result = f"📋 Channel Schedules ({len(schedules)}):\n\n"
        
        for s in schedules:
            status = "✅ ON" if s.is_active else "⏸️ OFF"
            kw_note = f" 🔍 {s.keyword}" if s.keyword else ""
            result += f"{status} @{s.channel_name}\n"
            result += f"   Time: {s.fetch_time} | Limit: {s.msg_limit}{kw_note}\n"
            result += f"   Last ID: {s.last_msg_id}\n\n"
        
        return result.strip()
    
    except Exception as e:
        return f"❌ Error: {str(e)}"

async def remove_channel_schedule(channel: str, target_group: str) -> str:
    """Remove a channel schedule."""
    try:
        channel = clean_channel_name(channel)
        
        db = get_db()
        schedule = db.query(ChannelSchedule).filter_by(
            channel_name=channel,
            target_group=target_group
        ).first()
        
        if not schedule:
            db.close()
            return f"❌ Schedule for @{channel} not found"
        
        # Remove scheduled job
        job_id = f"channel_{schedule.id}"
        if scheduler and scheduler.get_job(job_id):
            scheduler.remove_job(job_id)
        
        db.delete(schedule)
        db.commit()
        db.close()
        
        return f"🗑️ Removed schedule for @{channel}"
    
    except Exception as e:
        return f"❌ Error: {str(e)}"

async def activate_channel_schedule(channel: str, target_group: str) -> str:
    """Activate a channel schedule."""
    try:
        channel = clean_channel_name(channel)
        
        db = get_db()
        schedule = db.query(ChannelSchedule).filter_by(
            channel_name=channel,
            target_group=target_group
        ).first()
        
        if not schedule:
            db.close()
            return f"❌ Schedule for @{channel} not found"
        
        schedule.is_active = True
        db.commit()
        
        # Reschedule job
        _schedule_channel_job(schedule)
        
        db.close()
        
        return f"▶️ Activated @{channel}"
    
    except Exception as e:
        return f"❌ Error: {str(e)}"

async def deactivate_channel_schedule(channel: str, target_group: str) -> str:
    """Deactivate a channel schedule."""
    try:
        channel = clean_channel_name(channel)
        
        db = get_db()
        schedule = db.query(ChannelSchedule).filter_by(
            channel_name=channel,
            target_group=target_group
        ).first()
        
        if not schedule:
            db.close()
            return f"❌ Schedule for @{channel} not found"
        
        schedule.is_active = False
        db.commit()
        db.close()
        
        # Remove scheduled job
        job_id = f"channel_{schedule.id}"
        if scheduler and scheduler.get_job(job_id):
            scheduler.remove_job(job_id)
        
        return f"⏸️ Deactivated @{channel}"
    
    except Exception as e:
        return f"❌ Error: {str(e)}"

async def fetch_from_channel(channel: str, target_group: str, limit: int = 5, keyword: str = None) -> str:
    """
    Manually fetch messages from a channel now.
    
    Args:
        channel: Channel username
        target_group: Target group to forward to
        limit: Number of messages (1-10)
        keyword: Optional keyword filter (use + for multiple)
    """
    try:
        channel = clean_channel_name(channel)
        
        if limit < 1 or limit > 10:
            return "❌ Limit must be between 1 and 10"
        
        # Get channel entity
        try:
            channel_entity = await client.get_entity(channel)
        except:
            return f"❌ Cannot find channel @{channel}"
        
        # Get target group entity
        try:
            target_entity = await client.get_entity(target_group)
        except:
            return f"❌ Cannot find target group"
        
        # Fetch messages
        messages = await client.get_messages(channel_entity, limit=limit)
        
        if not messages:
            return f"⚠️ No messages found in @{channel}"
        
        # Filter by keyword if provided
        if keyword:
            keywords = keyword.split('+')
            filtered = []
            for msg in messages:
                if msg.text:
                    for kw in keywords:
                        if kw.lower() in msg.text.lower():
                            filtered.append(msg)
                            break
            messages = filtered
        
        if not messages:
            return f"⚠️ No messages match keyword in @{channel}"
        
        # Forward messages
        messages = sorted(messages, key=lambda m: m.id)
        count = 0
        for msg in messages:
            if msg.text or msg.media:
                await client.forward_messages(target_entity, msg)
                count += 1
        
        kw_note = f" (keyword: {keyword})" if keyword else ""
        return f"📥 Forwarded {count} messages from @{channel}{kw_note}"
    
    except Exception as e:
        return f"❌ Error: {str(e)}"

async def get_channel_schedule_details(channel: str, target_group: str) -> str:
    """Get details of a specific channel schedule."""
    try:
        channel = clean_channel_name(channel)
        
        db = get_db()
        schedule = db.query(ChannelSchedule).filter_by(
            channel_name=channel,
            target_group=target_group
        ).first()
        db.close()
        
        if not schedule:
            return f"❌ Schedule for @{channel} not found"
        
        status = "✅ Active" if schedule.is_active else "⏸️ Inactive"
        kw_note = f"\nKeyword: {schedule.keyword}" if schedule.keyword else ""
        
        result = f"📋 Schedule Details: @{schedule.channel_name}\n\n"
        result += f"Status: {status}\n"
        result += f"Time: {schedule.fetch_time}\n"
        result += f"Limit: {schedule.msg_limit} messages\n"
        result += f"Last Message ID: {schedule.last_msg_id}\n"
        result += f"Created: {schedule.created_at.strftime('%Y-%m-%d %H:%M')}{kw_note}"
        
        return result
    
    except Exception as e:
        return f"❌ Error: {str(e)}"

def _schedule_channel_job(schedule: ChannelSchedule):
    """Internal: Schedule a cron job for channel forwarding."""
    if not scheduler or not schedule.is_active:
        return
    
    job_id = f"channel_{schedule.id}"
    
    # Remove existing job if any
    if scheduler.get_job(job_id):
        scheduler.remove_job(job_id)
    
    # Parse time
    hour, minute = map(int, schedule.fetch_time.split(':'))
    
    # Add cron job - pass coroutine directly to AsyncIOScheduler
    scheduler.add_job(
        _execute_channel_forward,
        CronTrigger(hour=hour, minute=minute),
        args=[schedule.id],
        id=job_id,
        replace_existing=True,
        coalesce=True,
        max_instances=1
    )

async def _execute_channel_forward(schedule_id: int):
    """Internal: Execute scheduled channel forward."""
    try:
        _debug(f"[SCHEDULER] Starting forward for schedule_id={schedule_id}")
        
        db = get_db()
        schedule = db.query(ChannelSchedule).filter_by(id=schedule_id).first()
        
        if not schedule:
            _debug(f"[SCHEDULER] Schedule {schedule_id} not found in DB")
            db.close()
            return
        
        if not schedule.is_active:
            _debug(f"[SCHEDULER] Schedule {schedule_id} is inactive")
            db.close()
            return
        
        # Extract values before closing session
        channel_name = schedule.channel_name
        target_group = schedule.target_group
        msg_limit = schedule.msg_limit
        keyword = schedule.keyword
        last_msg_id = schedule.last_msg_id
        
        _debug(f"[SCHEDULER] Fetching from @{channel_name} -> {target_group}")
        
        # Get entities - convert target_group to int if it's a numeric string
        channel_entity = await client.get_entity(channel_name)
        
        # Handle target_group: convert to int if numeric
        try:
            target_id = int(target_group)
            target_entity = await client.get_entity(target_id)
        except ValueError:
            # Not numeric, use as-is (username)
            target_entity = await client.get_entity(target_group)
        
        _debug(f"[SCHEDULER] Entities resolved. Last msg ID: {last_msg_id}")
        
        # Fetch messages newer than last_msg_id
        messages = await client.get_messages(
            channel_entity,
            limit=msg_limit,
            min_id=last_msg_id
        )
        
        _debug(f"[SCHEDULER] Fetched {len(messages)} messages")
        
        if not messages:
            _debug("[SCHEDULER] No new messages")
            db.close()
            return
        
        # Filter by keyword if set
        if keyword:
            keywords = keyword.split('+')
            filtered = []
            for msg in messages:
                if msg.text:
                    for kw in keywords:
                        if kw.lower() in msg.text.lower():
                            filtered.append(msg)
                            break
            messages = filtered
            _debug(f"[SCHEDULER] After keyword filter: {len(messages)} messages")
        
        if not messages:
            _debug("[SCHEDULER] No messages after filtering")
            db.close()
            return
        
        # Forward messages
        messages = sorted(messages, key=lambda m: m.id)
        count = 0
        for msg in messages:
            if msg.text or msg.media:
                await client.forward_messages(target_entity, msg)
                count += 1
        
        _debug(f"[SCHEDULER] Forwarded {count} messages")
        
        # Update last_msg_id
        new_last_id = max(msg.id for msg in messages)
        schedule.last_msg_id = new_last_id
        db.commit()
        db.close()
        
        _debug(f"[SCHEDULER] Updated last_msg_id to {new_last_id}")
    
    except Exception as e:
        print(f"[SCHEDULER] Error in scheduled forward: {e}")
        import traceback
        traceback.print_exc()

def sync_all_schedules():
    """Sync all active schedules with scheduler."""
    if not scheduler:
        return
    
    db = get_db()
    schedules = db.query(ChannelSchedule).filter_by(is_active=True).all()
    
    for schedule in schedules:
        _schedule_channel_job(schedule)
    
    db.close()
