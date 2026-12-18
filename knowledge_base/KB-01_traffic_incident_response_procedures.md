# Traffic Incident Response Procedures

Document ID: KB-01 | Version 2.0 | Owner: Riyadh Traffic Management Centre (synthetic) | Classification: Internal

> SYNTHETIC DOCUMENT. Written for the Cognitive City prototype. It does not describe real procedures of any Saudi authority.

## 1. Purpose and scope

1.1 This procedure defines how the City Operations Centre (COC), the Traffic Management Centre (TMC) and partner agencies detect, verify and respond to traffic incidents on the city road network, including arterial roads, ring roads, signalised intersections and tunnels.

1.2 It applies to incidents detected by any source: fixed traffic cameras running edge video analytics, aerial drone units, environmental sensors, the unified emergency number (911), and citizen reports submitted through the city mobile application.

1.3 The procedure is used together with the Emergency Escalation Guide (KB-02, which includes the incident severity classification matrix), the Environmental Hazard and Aerial Verification Protocol (KB-03), the Responder and Public Messaging Standard (KB-04) and the Automated Decision Support Policy (KB-05). Part B of this document holds the traffic diversion and road closure rules (sections 9 to 16).

## 2. Definitions

2.1 **Traffic incident**: any non-recurring event that reduces road capacity or creates a risk to life, including collisions, vehicle fires, stalled vehicles, debris, pedestrians on carriageway and spillages.

2.2 **Multi-vehicle collision (MVC)**: a collision involving two or more motor vehicles. An MVC is confirmed when at least two independent sources agree, or when a single verified video source shows two or more vehicles in contact or stopped at abnormal angles across lanes.

2.3 **Corroboration**: agreement between independent sources about the same event within 600 metres and 15 minutes. Sources are independent when they come from different source types (camera, sensor, emergency call, citizen report, drone).

2.4 **Verification**: a human operator or a verified video source confirms the incident. Drone footage counts as a verified video source.

## 3. Detection and verification

3.1 Edge video analytics raise `stopped_vehicle`, `collision_suspected`, `congestion` and `pedestrian_on_road` events. Analytics confidence below 0.5 is treated as advisory and must be corroborated before any dispatch.

3.2 A single citizen report without corroboration is treated as unverified. The operator shall request camera or drone verification before dispatching more than one agency, except where the report describes injuries, fire or a trapped person, in which case section 4 applies immediately.

3.3 When a camera, an emergency call and a citizen report describe the same location within 15 minutes, the incident is considered corroborated and response shall not be delayed for further verification.

3.4 The city drone unit flies a continuous patrol of traffic hotspots and streams video at all times. Every newly opened incident of Medium severity or above is recommended for aerial verification; the operator confirms the tasking with one action, under a standing authorisation for observe-only flights at 60 metres or higher with no descent over responders (KB-03 section 10). Drone footage that confirms the incident counts as verified video (section 2.4); footage that contradicts it is recorded as conflicting evidence. Flights below 30 metres, or over an active rescue, require duty-officer approval. The indoor demonstration unit always requires operator confirmation (KB-03 section 10.4).

3.5 Smoke detected by a roadside environmental sensor near a collision is treated as a possible vehicle fire until disproven by video.

## 4. Mandatory responders by incident type

4.1 **Multi-vehicle collision**: dispatch Saudi Red Crescent Authority (emergency medical services, 997), Traffic Police (993) and notify the Traffic Management Centre to manage signals and traffic flow. Red Crescent is dispatched for every MVC, even when no injuries are reported, because injuries in MVCs are under-reported in the first minutes.

4.2 **Single-vehicle collision**: dispatch Traffic Police. Dispatch Red Crescent when injuries are reported or suspected.

4.3 **Collision with fire or smoke**: in addition to 4.1 or 4.2, dispatch Civil Defense (fire and rescue, 998). Responders shall approach from upwind (see KB-03 section 5).

4.4 **Vehicle fire**: dispatch Civil Defense, Red Crescent and Traffic Police, and notify the Traffic Management Centre.

4.5 **Pedestrian struck or pedestrian on carriageway**: dispatch Red Crescent and Traffic Police. Signals on the affected approach should be held on red for the pedestrian's protection.

4.6 **Road obstruction (debris, stalled vehicle, spillage)**: dispatch Traffic Police and notify the Traffic Management Centre. Request a recovery truck if the obstruction is a vehicle.

4.7 **Non-recurring congestion without an identified cause**: the Traffic Management Centre adjusts signal timing and posts variable message sign (VMS) advisories. No field dispatch is required unless the cause is identified as an incident.

## 5. Response actions

5.1 **Alert emergency services**: the COC operator sends the incident package (location, type, severity, number of vehicles, hazards, best approach route) to each mandatory responder through the unified dispatch platform.

5.2 **Dispatch traffic management team**: the TMC assigns a field team to set up cones and lane closures, and retimes upstream signals to meter traffic into the incident zone.

5.3 **Reroute nearby traffic**: apply the diversion plan for the location from KB-01. Diversions are announced on VMS boards, navigation app partners and city radio.

5.4 **Notify city operations centre**: the COC duty officer is notified for every incident of High severity or above (see KB-02 section 2.2) so that cross-agency coordination can start.

5.5 **Protect the scene**: the first unit on scene creates a protected work zone at least 50 metres upstream of the incident on high-speed roads (ring roads, King Fahd Road) and 20 metres on urban streets.

5.6 **Preserve evidence**: camera recordings covering the incident are retained for 30 days and flagged for the Traffic Police investigation unit.

## 6. Response time targets

6.1 Red Crescent arrival: 10 minutes in the urban core, 15 minutes elsewhere.

6.2 Traffic Police arrival: 12 minutes.

6.3 Civil Defense arrival for vehicle fires: 8 minutes.

6.4 Diversion active on VMS: 5 minutes after the incident is classified High or above.

## 7. Clearance and recovery

7.1 Lanes are reopened in stages once Traffic Police release the scene. The TMC restores normal signal timing in steps of no more than 20% per cycle to avoid a secondary queue shockwave.

7.2 Secondary incident risk is highest within 30 minutes after the primary incident; VMS warnings shall remain active until the queue has cleared.

7.3 The incident record is closed only after the final incident report is generated and attached to the case.

## 8. Records

8.1 Every incident shall have a report containing: incident type, severity, confidence, timeline of events, recommended and executed actions, responders alerted, the policy references used, and the identity of the duty officer who approved any escalation.

# Part B: Traffic Diversion and Road Closure Rules

## 9. Traffic diversion and road closure: purpose

9.1 These rules define when traffic must be diverted away from an incident, when a road may be closed, who decides, and how diversions are communicated. They apply to all roads managed by the Traffic Management Centre (TMC).

## 10. When diversion is required

10.1 A diversion plan shall be activated when two or more lanes in one direction are blocked, regardless of incident type.

10.2 A diversion plan shall be activated for any collision, vehicle fire or road obstruction classified High or Critical under KB-02.

10.3 A diversion may be activated at the TMC operator's discretion for Medium incidents when the queue length exceeds 1 km or is growing faster than 200 metres per minute.

10.4 For congestion caused by planned events (football matches, concerts, Riyadh Season events), the event traffic plan applies instead of an incident diversion.

## 11. Choosing the diversion route

11.1 Use the pre-approved diversion routes for the location held in the TMC diversion catalogue. Pre-approved routes have been checked for capacity, heavy-vehicle suitability and the absence of school zones.

11.2 A diversion route must not pass within 300 metres of the incident scene downstream of the closure, to keep the emergency access corridor clear.

11.3 Emergency access corridor: at least one lane (or the hard shoulder on ring roads) shall be kept clear for Red Crescent and Civil Defense vehicles approaching the scene.

11.4 Heavy vehicles (more than 3.5 tonnes) shall be diverted at the previous major interchange, not at the last exit before the scene.

## 12. Road closure

12.1 Full closure of a carriageway may be ordered by Traffic Police on scene or by the TMC duty supervisor.

12.2 Closure of a ring road (Northern, Eastern, Southern or Second Ring Road) or King Fahd Road for more than 30 minutes requires notification of the City Operations Centre duty officer (KB-02).

12.3 Closures expected to exceed two hours on a ring road escalate to Level 3 (KB-02 section 3.4).

## 13. Signal control

13.1 Upstream signals are retimed to meter inflow into the incident zone: reduce green time on approaches feeding the incident by 30 to 50%.

13.2 Signals on diversion routes receive extended green phases for the diverted movement.

13.3 Signal changes are reverted in steps of no more than 20% per cycle after the incident is cleared (see KB-01 section 7.1).

## 14. Communicating diversions and closures

14.1 Variable message signs (VMS) upstream of the incident display the closure and the diversion within 5 minutes of activation.

14.2 Navigation partners receive the closure as a road event through the city data feed.

14.3 Public messages follow KB-02 section 6.3: state location, impact and alternative route; do not speculate about causes.

## 15. Example diversion plans

15.1 **Intersection A (King Fahd Road / King Abdullah Road)**: northbound King Fahd Road traffic exits early at Al Takhassusi Street and continues north to the Northern Ring Road; eastbound King Abdullah Road traffic diverts via Olaya Street northbound.

15.2 **Northern Ring Road, Exit 5**: eastbound traffic exits at Exit 4 (King Abdulaziz Road) and rejoins at Exit 7; the parallel service road is used between Exits 4 and 6.

15.3 **Intersection B (Olaya Street / Tahlia)**: southbound Olaya Street diverts via Al Urubah Road to King Fahd Road.

## 16. Removal of diversion

16.1 A diversion is removed when Traffic Police reopen the lanes and the queue upstream has fallen below 300 metres.
