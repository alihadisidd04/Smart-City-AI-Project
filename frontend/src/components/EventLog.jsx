import { useRef, useEffect } from 'react';

function classifyEvent(text) {
  const lower = text.toLowerCase();
  if (lower.includes('blocked') || lower.includes('block')) return 'blocked';
  if (lower.includes('unblocked') || lower.includes('unblock')) return 'unblocked';
  if (lower.includes('emergency') || lower.includes('🚨') || lower.includes('trapped')) return 'emergency';
  if (lower.includes('complete') || lower.includes('✓') || lower.includes('solved') || lower.includes('ready')) return 'info';
  return '';
}

export default function EventLog({ events }) {
  const containerRef = useRef(null);

  // Auto-scroll to bottom when events update
  useEffect(() => {
    if (containerRef.current) {
      containerRef.current.scrollTop = containerRef.current.scrollHeight;
    }
  }, [events]);

  const displayEvents = (events || []).slice(-80);

  return (
    <div className="event-log" ref={containerRef}>
      {displayEvents.map((evt, idx) => (
        <div key={idx} className={`event-line ${classifyEvent(evt)}`}>
          {evt}
        </div>
      ))}
      {(!events || events.length === 0) && (
        <div className="event-line" style={{ fontStyle: 'italic' }}>
          No events yet. Initialize the city to begin.
        </div>
      )}
    </div>
  );
}
