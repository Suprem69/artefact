import http.server
from urllib.parse import urlparse
from urllib.parse import parse_qs

#Classe permettant de gérer les requêtes HTTP. Elle étend la classe SimpleHTTPRequestHandler utilisée par le serveur HTTP
class GestionnaireRequetes(http.server.SimpleHTTPRequestHandler):
	def _set_headers(self, code):
		self.send_response(code)
		self.end_headers()

	#traitement d'une requete GET: ici seul "/index.html" (ou "/") est traité, toute autre requète répond 404
	#do_GET est une methode de la classe SimpleHTTPRequestHandler que nous surchargeons (remplaçons) ici
	def do_GET(self):
		if self.path == '/' or self.path == '' or self.path.startswith('/html_artefact'):
			try:
				self.send_response(200)
				self.send_header('Content-type', 'text/html')
				self.end_headers()

				# Lire le contenu du fichier index.html
				with open('html_artefact.html', 'rb') as file:
					html_content = file.read()

				# Mettre le fichier lu comme corps de la réponse
				self.wfile.write(html_content)
			#erreur de lecture, on renvoi un code "server error" au client
			except:
				self._set_headers(500)
		else:
			self._set_headers(404)

	#traitement d'une requete POST: on affiche l'URL envoyé et les paramètres de requètes
	#do_POST est une methode de la classe SimpleHTTPRequestHandler que nous surchargeons (remplaçons) ici
	def do_POST(self):
		#dans cet exemple, on s'attend à recevoir une requete POST dont l'URL est "/commandes?type=STRING&val=INTEGER"
		if self.path.startswith('/commandes'):
			try:
				parsed_url = urlparse(self.path)
				cmd_type = parse_qs(parsed_url.query)['type'][0]
				user_val = int(  parse_qs(parsed_url.query)['val'][0] )
				print('Type is ' + cmd_type + ' value is ' + str(user_val))
				self._set_headers(200)
			except:
				print('Failed to parse POST ' + str(self.path) )
				self._set_headers(400)
		else:
			print('Unknown request ' + str(self.path) )
			self._set_headers(400)

# Créer un objet de la classe GestionnaireRequetes
mon_gestionnaire = GestionnaireRequetes

#créer un serveur HTTP sur le port 8080
PORT = 8080
httpd = http.server.HTTPServer(("", PORT), mon_gestionnaire)

#on lance le serveur pour qu'il tourne jusqu'à l'arrêt du programme
httpd.serve_forever()