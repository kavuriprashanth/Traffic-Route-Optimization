const EARTH_RADIUS_M = 6_371_000;

function toRadians(degrees) {
  return (degrees * Math.PI) / 180;
}

export function distanceBetweenPointsMeters(a, b) {
  if (!a || !b || ![a.lat, a.lng, b.lat, b.lng].every(Number.isFinite)) {
    return Number.POSITIVE_INFINITY;
  }

  const lat1 = toRadians(a.lat);
  const lat2 = toRadians(b.lat);
  const deltaLat = lat2 - lat1;
  const deltaLng = toRadians(b.lng - a.lng);
  const haversine =
    Math.sin(deltaLat / 2) ** 2 +
    Math.cos(lat1) * Math.cos(lat2) * Math.sin(deltaLng / 2) ** 2;
  const boundedHaversine = Math.max(0, Math.min(1, haversine));
  return (
    2 *
    EARTH_RADIUS_M *
    Math.atan2(Math.sqrt(boundedHaversine), Math.sqrt(1 - boundedHaversine))
  );
}

export function getRouteProgress(position, geometry) {
  if (
    !position ||
    !Array.isArray(geometry) ||
    geometry.length < 2 ||
    ![position.lat, position.lng].every(Number.isFinite)
  ) {
    return null;
  }

  let distanceBeforeSegmentM = 0;
  let bestProgressM = 0;
  let closestDistanceM = Number.POSITIVE_INFINITY;

  for (let index = 0; index < geometry.length - 1; index += 1) {
    const [startLat, startLng] = geometry[index];
    const [endLat, endLng] = geometry[index + 1];
    if (![startLat, startLng, endLat, endLng].every(Number.isFinite)) continue;

    const segmentLengthM = distanceBetweenPointsMeters(
      { lat: startLat, lng: startLng },
      { lat: endLat, lng: endLng }
    );
    if (!Number.isFinite(segmentLengthM)) continue;

    const cosine = Math.cos(toRadians((startLat + endLat + position.lat) / 3));
    const startX = toRadians(startLng) * cosine;
    const endX = toRadians(endLng) * cosine;
    const positionX = toRadians(position.lng) * cosine;
    const startY = toRadians(startLat);
    const endY = toRadians(endLat);
    const positionY = toRadians(position.lat);
    const segmentX = endX - startX;
    const segmentY = endY - startY;
    const lengthSquared = segmentX ** 2 + segmentY ** 2;
    const fraction =
      lengthSquared === 0
        ? 0
        : Math.max(
            0,
            Math.min(
              1,
              ((positionX - startX) * segmentX + (positionY - startY) * segmentY) /
                lengthSquared
            )
          );
    const projectedPoint = {
      lat: startLat + (endLat - startLat) * fraction,
      lng: startLng + (endLng - startLng) * fraction,
    };
    const crossTrackM = distanceBetweenPointsMeters(position, projectedPoint);

    if (crossTrackM < closestDistanceM) {
      closestDistanceM = crossTrackM;
      bestProgressM = distanceBeforeSegmentM + segmentLengthM * fraction;
    }
    distanceBeforeSegmentM += segmentLengthM;
  }

  if (!Number.isFinite(closestDistanceM)) return null;
  return {
    distanceAlongKm: bestProgressM / 1000,
    distanceFromRouteM: closestDistanceM,
  };
}

export function getActiveStepIndex(steps, distanceAlongKm) {
  if (!Array.isArray(steps) || steps.length === 0) return -1;

  let cumulativeDistanceKm = 0;
  for (let index = 0; index < steps.length; index += 1) {
    const stepDistanceKm = Number(steps[index]?.distance_km);
    cumulativeDistanceKm += Number.isFinite(stepDistanceKm) ? Math.max(0, stepDistanceKm) : 0;
    if (distanceAlongKm <= cumulativeDistanceKm) return index;
  }
  return steps.length - 1;
}
