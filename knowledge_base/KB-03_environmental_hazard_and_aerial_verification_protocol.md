# Environmental Hazard and Aerial Verification Protocol

Document ID: KB-03 | Version 2.0 | Owner: City Operations Centre with the environment authority and the Drone Unit (synthetic) | Classification: Internal

> SYNTHETIC DOCUMENT. Written for the Cognitive City prototype. It does not describe real procedures of any Saudi authority or of the General Authority of Civil Aviation.

## 1. Purpose

1.1 This protocol covers environmental hazards detected by the roadside sensor network: smoke, carbon monoxide (CO), fine particulate matter (PM2.5) and coarse particulate matter (PM10, mostly dust). It defines thresholds, verification and responders.

## 2. Sensor network

2.1 Each roadside node measures PM2.5, PM10, CO, smoke obscuration and air temperature every 10 seconds and publishes a reading to the city event bus. Readings above threshold are published as threshold events.

2.2 Sensor readings are considered reliable when two consecutive readings exceed the threshold. A single spike is logged but does not trigger response.

## 3. Thresholds

3.1 **Smoke obscuration**: alert at 4% per metre or above. Smoke above threshold near a road is treated as a possible fire until disproven by video (KB-01 section 3.5).

3.2 **Carbon monoxide**: alert at 35 ppm (one-hour exposure limit); danger at 200 ppm at street level, which is Critical under KB-02 section 10.1.

3.3 **PM2.5**: alert at 150 micrograms per cubic metre (24-hour average) for public advisory purposes.

3.4 **PM10 (dust)**: advisory at 300 micrograms per cubic metre; visibility hazard at 600 micrograms per cubic metre or more. Dust events are common in spring and summer; a city-wide dust event usually affects several sensors within 30 minutes.

## 4. Responders

4.1 **Smoke or CO above alert threshold**: notify Civil Defense to investigate the source and the environment authority (National Center for Environmental Compliance).

4.2 **Smoke near a road with traffic impact**: follow KB-01 section 4.3 (collision with fire or smoke).

4.3 **Dust events**: the environment authority issues the public advisory; the Traffic Management Centre posts speed-reduction messages on variable message signs; High-severity dust events notify the City Operations Centre.

4.4 **Smoke from a known activity (construction, permitted burning)**: Civil Defense verifies the source; if confirmed as controlled, the incident is closed as Medium (KB-02 section 10.3) without traffic measures.

## 5. Approach and protection

5.1 Responders approach smoke and fire scenes from upwind. Wind direction and speed are taken from the city weather feed. In Riyadh, the prevailing wind is from the north to north-west.

5.2 When CO exceeds 35 ppm, responders without breathing apparatus remain at least 50 metres from the source.

5.3 Public advice during smoke events: keep vehicle windows closed and set air conditioning to recirculate.

## 6. Correlation with traffic data

6.1 Smoke threshold events within 600 metres and 15 minutes of a traffic camera event (stopped vehicles, collision) shall be correlated into the same incident.

6.2 Smoke without any traffic anomaly is handled as an environmental incident only.

6.3 PM10 rising at several sensors in the same direction of travel indicates a moving dust front; the Traffic Management Centre should warn roads downwind first.

## 7. Records

7.1 Environmental incidents record the peak readings, the duration above threshold, the confirmed source and the advisories issued.

# Part B: Aerial Drone Verification Operations

## 8. Aerial drone verification: purpose and scope

8.1 This part defines how the city drone unit verifies incidents from the air: when a flight is requested, who authorises it, how the drone behaves over a scene, and how its observations are reported back as evidence.

8.2 It applies to the patrol drones operated over the road network and to the indoor demonstration unit used in the operations centre. It complements KB-01 section 3.4 (aerial verification) and KB-02 section 13 (re-classification on new evidence).

8.3 The drone unit verifies; it does not respond. Drones never replace a field unit, never carry payloads, and never interact with people on the ground.

## 9. Aerial verification definitions

9.1 **Verification flight**: a flight whose only purpose is to observe an incident location and report what is visible.

9.2 **Patrol unit**: an outdoor drone flying a continuous route over traffic hotspots and streaming video to the operations centre.

9.3 **Indoor demonstration unit**: a small drone (for example a Tello EDU class aircraft) flown inside the operations centre to demonstrate the verification workflow. It flies at most 2 metres above the floor.

9.4 **Drone verdict**: the structured result of a verification flight: what was observed, how many vehicles and persons, whether the incident is confirmed, contradicted or inconclusive.

## 10. Tasking and authorisation

10.1 Every newly opened incident of Medium severity or above is recommended for aerial verification. The recommendation appears on the operator console with the incident location and the nearest available drone.

10.2 Patrol units fly under a standing authorisation for verification flights at 60 metres or higher, observe-only. The operator confirms each tasking with one action on the console; no further approval is needed within the standing authorisation.

10.3 The following always require explicit duty-officer approval: flights below 30 metres, flights over an active rescue, flights within 500 metres of a hospital helipad, and flights over crowds at planned events.

10.4 The indoor demonstration unit always requires operator confirmation for every flight, even though it is outside the outdoor standing authorisation. This keeps the human decision visible in demonstrations.

10.5 Automated recommendation systems may propose a verification flight and prepare the mission, but may not launch a drone. Launch requires the operator action defined in 10.2 or 10.4.

## 11. Flight limits

11.1 No outdoor flight when the mean wind speed exceeds 30 km/h, when gusts exceed 40 km/h, when visibility is below 1 km (including dust events with PM10 at or above 600 micrograms per cubic metre), or during rain.

11.2 A drone returns to its home point when its battery reaches 30%, regardless of the mission state.

11.3 Outdoor units hover at least 60 metres above the road and at least 50 metres horizontally from responders working on the scene. They never descend over responders.

11.4 The indoor demonstration unit takes off, rises to hover height (about 1 to 2 metres), may rotate on the spot to scan the room, and lands automatically after 60 seconds or immediately when the operator presses "land". It never moves towards a person.

11.5 If the video link is lost for more than 5 seconds, the drone holds position; after 15 seconds it returns home (outdoor) or lands (indoor).

## 12. On-scene observation

12.1 On arrival the drone holds a stable hover and streams video for at least 10 seconds before a verdict is formed.

12.2 The verification pipeline runs the same object detection as the fixed cameras, using a model trained for aerial viewpoints, and counts persons, vehicles and stopped vehicles in view.

12.3 A verdict is formed after at least 2 seconds of continuous tracking of the objects it relies on. A single frame is not sufficient.

12.4 The drone verdict states only what is visible. It shall not infer injuries, causes or blame.

## 13. Reporting the verdict

13.1 The verdict is published to the city event bus as a `drone_verification` event, with the counts, a short description, keyframes and the video offset.

13.2 A verdict **confirms** an incident when it shows the vehicles or hazard described by the other sources at the incident location. Drone footage that confirms an incident counts as verified video under KB-01 section 2.4.

13.3 A verdict **contradicts** an incident when the location is clearly visible and shows normal traffic and no hazard. Contradicting footage is recorded as conflicting evidence; it lowers confidence but does not by itself close an incident of High severity or above (KB-02 section 13.1: downgrades require verification, and a High incident needs a field unit or a second video source to be downgraded).

13.4 A verdict is **inconclusive** when the view is blocked, the light is insufficient or the flight was aborted. Inconclusive verdicts do not change confidence.

13.5 Each new verdict triggers a re-assessment of the incident: classification, severity and confidence are recomputed with the drone as an additional independent source (source type: drone).

## 14. Drone privacy and data handling

14.1 Drone video is used only for incident verification. It is not used for identification of individuals or for enforcement.

14.2 Recordings are retained for 30 days together with the incident record, unless flagged for investigation by Traffic Police (KB-01 section 5.6).

14.3 Live drone video stays within the city network. Only the verdict, the counts and selected keyframes are attached to the incident record.

## 15. Drone flight records

15.1 Every verification flight records: incident id, drone id, operator who confirmed the flight, take-off and landing times, verdict, and any abort reason.
