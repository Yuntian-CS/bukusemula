// https://docs.djangoproject.com/en/3.2/ref/csrf/#acquiring-the-token-if-csrf-use-sessions-and-csrf-cookie-httponly-are-false
function getCookie(name) {
	let cookieValue = null;
	if (document.cookie && document.cookie !== "") {
		const cookies = document.cookie.split(";");
		for (let i = 0; i < cookies.length; i++) {
			const cookie = cookies[i].trim();
			if (cookie.substring(0, name.length + 1) === (name + "=")) {
				cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
				break;
			}
		}
	}
	return cookieValue;
}

function getAllInquiries(url) {
	fetch(url, {
		headers: {
			"X-Requested-With": "XMLHttpRequest",
		},
	})
		.then(response => {
			if (!response.ok) throw new Error(`HTTP error ${response.status}`);
			return response.json();
		})
		.then(data => {
			const inquiryList = document.getElementById("inquiryList");
			inquiryList.innerHTML = "";

			(data.context || []).forEach(inquiry => {
				const li = document.createElement("li");
				li.className = "mb-3";

				const fields = [
					["ID", inquiry.id],
					["Sender", inquiry.sender],
					["Receiver", inquiry.receiver],
					["Content", inquiry.content],
					["Content Type", inquiry.content_type],
					["Timestamp", inquiry.timestamp],
				];

				fields.forEach(([label, value]) => {
					const p = document.createElement("p");
					p.className = "mb-1";
					const strong = document.createElement("strong");
					strong.textContent = `${label}: `;
					p.appendChild(strong);
					p.appendChild(document.createTextNode(value ?? ""));
					li.appendChild(p);
				});

				inquiryList.appendChild(li);
			});
		})
		.catch(error => {
			console.error("Failed to fetch inquiries:", error);
		});
}

function addInquiry(url, payload) {
	fetch(url, {
		method: "POST",
		credentials: "same-origin",
		headers: {
			"Content-Type": "application/json",
			"X-Requested-With": "XMLHttpRequest",
			"X-CSRFToken": getCookie("csrftoken"),
		},
		body: JSON.stringify({ payload: payload }),
	})
		.then(response => {
			if (!response.ok) throw new Error(`HTTP error ${response.status}`);
			return response.json();
		})
		.then(data => {
			console.log(data);
		})
		.catch(error => {
			console.error("Failed to create inquiry:", error);
		});
}

function updateInquiry(url, payload) {
	fetch(url, {
		method: "PUT",
		credentials: "same-origin",
		headers: {
			"Content-Type": "application/json",
			"X-Requested-With": "XMLHttpRequest",
			"X-CSRFToken": getCookie("csrftoken"),
		},
		body: JSON.stringify({ payload: payload }),
	})
		.then(response => {
			if (!response.ok) throw new Error(`HTTP error ${response.status}`);
			return response.json();
		})
		.then(data => {
			console.log(data);
		})
		.catch(error => {
			console.error("Failed to update inquiry:", error);
		});
}

function deleteInquiry(url) {
	fetch(url, {
		method: "DELETE",
		credentials: "same-origin",
		headers: {
			"X-Requested-With": "XMLHttpRequest",
			"X-CSRFToken": getCookie("csrftoken"),
		},
	})
		.then(response => {
			if (!response.ok) throw new Error(`HTTP error ${response.status}`);
			return response.json();
		})
		.then(data => {
			console.log(data);
		})
		.catch(error => {
			console.error("Failed to delete inquiry:", error);
		});
}
