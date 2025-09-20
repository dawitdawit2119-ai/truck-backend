function handler(event) {
  var response = event.response;
  if (response.headers) {
    delete response.headers.server;
    response.headers.server = { value: "wetruck" };
  }
  return response;
}
